from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

import pymysql
from werkzeug.security import generate_password_hash

from app import create_app
from library import BusinessError


DEMO_PASSWORD = "BookDemo2026!"


class LibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory(prefix="library-tests-")
        cls.addClassCleanup(cls.scratch.cleanup)
        cls.app = create_app({"TESTING": True, "DATA_DIR": cls.scratch.name})
        cls.library = cls.app.extensions["library"]
        cls.addClassCleanup(cls.library.close)

    def login(self, username, password=DEMO_PASSWORD):
        client = self.app.test_client()
        self.assertEqual(client.get("/login").status_code, 200)
        response = self.post(client, "/login", username=username, password=password)
        self.assertEqual(response.status_code, 302)
        return client

    def post(self, client, path, **fields):
        with client.session_transaction() as state:
            token = state.get("csrf_token")
        if not token:
            client.get("/")
            with client.session_transaction() as state:
                token = state["csrf_token"]
        return client.post(path, data={"csrf_token": token, **fields})

    def reader_id(self, username):
        return self.library.account(username=username)["id"]

    def current_stock(self, book_id):
        book = self.library.get_book(book_id)
        return book["available_copies"], book["total_copies"]

    def add_reader(self, username, limit=5, enabled=1):
        self.library.save_reader({
            "username": username, "display_name": username, "enabled": enabled,
            "loan_limit": limit, "password_hash": generate_password_hash(DEMO_PASSWORD),
        })
        return self.reader_id(username)

    def test_01_routes_login_permissions_and_private_data(self):
        anonymous = self.app.test_client()
        self.assertEqual(anonymous.get("/").status_code, 302)
        self.assertEqual(anonymous.post("/login").status_code, 400)
        self.assertEqual(anonymous.get("/login").status_code, 200)
        bad_login = self.post(anonymous, "/login", username="reader", password="wrong")
        self.assertEqual(bad_login.status_code, 401)
        reader = self.login("reader")
        other = self.login("reader2")
        admin = self.login("admin")
        self.assertIn("三体", reader.get("/my-loans").get_data(as_text=True))
        self.assertNotIn("数据库系统概念", reader.get("/my-loans?reader_id=3").get_data(as_text=True))
        self.assertIn("数据库系统概念", other.get("/my-loans").get_data(as_text=True))
        self.assertEqual(reader.get("/books/18").status_code, 404)
        self.assertNotIn("图书编目练习册", reader.get("/").get_data(as_text=True))
        self.assertEqual(reader.get("/manage/readers").status_code, 403)
        self.assertEqual(self.post(reader, "/manage/loans/borrow", book_id=12, reader_id=2).status_code, 403)
        for path in (
            "/manage", "/manage/books", "/manage/books/new", "/manage/books/1/edit",
            "/manage/readers", "/manage/readers/2/edit", "/manage/loans", "/manage/reference",
        ):
            with self.subTest(path=path):
                self.assertEqual(admin.get(path).status_code, 200)
        self.assertEqual(self.post(reader, "/logout").status_code, 302)
        self.assertEqual(reader.get("/my-loans").status_code, 302)

    def test_02_keyword_semantic_and_live_stock(self):
        books = self.library.catalog(query="刘慈欣")
        self.assertEqual({book["title"] for book in books}, {"三体", "球状闪电"})
        books = self.library.catalog(
            query="想看人工智能、机器人和未来社会的科幻小说", mode="semantic", category=1, available=True
        )
        self.assertGreaterEqual(len(books), 2)
        self.assertIn("我，机器人", [book["title"] for book in books[:3]])
        self.assertTrue(all(book["category_id"] == 1 and book["available_copies"] > 0 for book in books))
        distances = [book["distance"] for book in books]
        self.assertEqual(distances, sorted(distances))
        self.assertFalse(self.library.catalog(query="%未录入%"))

    def test_03_book_create_update_hide_and_delete(self):
        admin = self.login("admin")
        values = {
            "code": "TEST-BOOK", "title": "人工智能检索测试", "category_id": "1", "summary": "未来机器人协作",
            "topics": "机器人 科幻", "total_copies": "1", "is_public": "1", "author_ids": ["1", "2"],
        }
        self.assertEqual(self.post(admin, "/manage/books/new", **values).status_code, 302)
        book = self.library.catalog(query="TEST-BOOK")[0]
        book_id = book["id"]
        self.assertEqual(book["authors"], "刘慈欣、艾萨克·阿西莫夫")
        old_vector = self.library.embedding.books([values])[0]
        values.update(title="古代航海及遗址调查", topics="历史 航海", summary="海港考古发现古代陶瓷")
        self.assertEqual(self.post(admin, f"/manage/books/{book_id}/edit", **values).status_code, 302)
        with self.library.cursor() as cursor:
            cursor.execute("SELECT l2_distance(embedding,%s) AS distance FROM books WHERE id=%s", (old_vector, book_id))
            self.assertGreater(cursor.fetchone()["distance"], .1)
        values["is_public"] = "0"
        self.assertEqual(self.post(admin, f"/manage/books/{book_id}/edit", **values).status_code, 302)
        self.assertIsNone(self.library.get_book(book_id, public_only=True))
        with self.library.cursor() as cursor:
            cursor.execute("SELECT embedding IS NULL AS absent FROM books WHERE id=%s", (book_id,))
            self.assertEqual(cursor.fetchone()["absent"], 1)
        self.assertEqual(self.post(admin, f"/manage/books/{book_id}/remove").status_code, 302)
        self.assertIsNone(self.library.get_book(book_id))
        self.assertEqual(self.post(admin, "/manage/books/new", **dict(values, total_copies="-1")).status_code, 400)

    def test_04_borrow_renew_return_and_reject_duplicates(self):
        admin = self.login("admin")
        book_id = 12
        reader = self.reader_id("reader")
        second = self.add_reader("test-second")
        self.assertEqual(self.current_stock(book_id), (1, 1))
        self.assertEqual(self.post(admin, "/manage/loans/borrow", book_id=book_id, reader_id=reader).status_code, 302)
        row = self.library.loans(reader_id=reader, status="active", query="瓦尔登湖")[0]
        original_due = row["due_at"]
        self.assertEqual(self.current_stock(book_id), (0, 1))
        with self.assertRaisesRegex(BusinessError, "已有该书"):
            self.library.borrow(book_id, reader, 1)
        with self.assertRaisesRegex(BusinessError, "库存不足"):
            self.library.borrow(book_id, second, 1)
        with self.assertRaisesRegex(BusinessError, "在借记录"):
            self.library.remove_book(book_id)
        action_url = f"/manage/loans/{row['id']}/action"
        for _ in range(2):
            self.assertEqual(self.post(admin, action_url, action="renew").status_code, 302)
        renewed = self.library.loans(reader_id=reader, status="active", query="瓦尔登湖")[0]
        self.assertEqual(renewed["renewal_count"], 2)
        self.assertEqual(renewed["due_at"], original_due + timedelta(days=14))
        with self.assertRaisesRegex(BusinessError, "续借两次"):
            self.library.change_loan(row["id"], "renew", 1)
        self.assertEqual(self.post(admin, action_url, action="returned").status_code, 302)
        self.assertEqual(self.current_stock(book_id), (1, 1))
        with self.assertRaisesRegex(BusinessError, "已经办结"):
            self.library.change_loan(row["id"], "returned", 1)
        self.assertEqual(self.current_stock(book_id), (1, 1))

    def test_05_failure_rolls_back_stock_and_invalid_readers(self):
        reader = self.reader_id("reader")
        stock = self.current_stock(14)
        existing = len(self.library.loans(reader_id=reader))
        with self.assertRaises(pymysql.err.IntegrityError):
            self.library.borrow(14, reader, 999_999_999)
        self.assertEqual(self.current_stock(14), stock)
        self.assertEqual(len(self.library.loans(reader_id=reader)), existing)
        disabled = self.add_reader("test-disabled", enabled=0)
        no_quota = self.add_reader("test-no-quota", limit=0)
        with self.assertRaisesRegex(BusinessError, "资格已暂停"):
            self.library.borrow(14, disabled, 1)
        with self.assertRaisesRegex(BusinessError, "借阅上限"):
            self.library.borrow(14, no_quota, 1)
        with self.assertRaisesRegex(BusinessError, "逾期未还"):
            self.library.borrow(14, self.reader_id("reader2"), 1)
        overdue = self.library.loans(reader_id=self.reader_id("reader2"), status="overdue")[0]
        with self.assertRaisesRegex(BusinessError, "逾期图书"):
            self.library.change_loan(overdue["id"], "renew", 1)

    def test_06_loss_damage_and_historical_archive(self):
        reader = self.reader_id("reader")
        for book_id, action in ((13, "lost"), (15, "damaged")):
            with self.subTest(status=action):
                before = self.current_stock(book_id)
                loan = self.library.borrow(book_id, reader, 1)
                self.library.change_loan(loan, action, 1)
                self.assertEqual(self.current_stock(book_id), (before[0] - 1, before[1] - 1))
                self.assertEqual(self.library.loans(reader_id=reader, status=action)[0]["id"], loan)
        self.assertIn("历史", self.library.remove_book(15))
        self.assertIsNotNone(self.library.get_book(15)["archived_at"])
        self.assertIsNone(self.library.get_book(15, public_only=True))

    def test_07_two_readers_race_for_last_copy(self):
        first = self.add_reader("test-race-1")
        second = self.add_reader("test-race-2")
        book_id = self.library.save_book({
            "code": "RACE-BOOK", "title": "并发测试用书", "category_id": 1, "summary": "库存并发",
            "topics": "数据库", "total_copies": 1, "is_public": 1, "author_ids": [1],
        })
        gate = Barrier(2)

        def attempt(reader_id):
            gate.wait(timeout=10)
            try:
                return self.library.borrow(book_id, reader_id, 1)
            except BusinessError as error:
                return str(error)

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, (first, second)))
        successes = [value for value in results if isinstance(value, int)]
        self.assertEqual(len(successes), 1, results)
        self.assertTrue(any(isinstance(value, str) and "库存不足" in value for value in results), results)
        self.assertEqual(self.current_stock(book_id), (0, 1))
        self.library.change_loan(successes[0], "returned", 1)

    def test_08_reference_constraints_aggregate_and_inventory(self):
        with self.assertRaises(pymysql.err.IntegrityError):
            self.library.change_reference("categories", "delete", 1, "")
        self.library.change_reference("categories", "create", None, "测试类别")
        item = next(row for row in self.library.reference("categories") if row["name"] == "测试类别")
        self.library.change_reference("categories", "update", item["id"], "测试类别已修改")
        self.library.change_reference("categories", "delete", item["id"], "")
        counts, popular, categories = self.library.dashboard()
        self.assertGreaterEqual(counts["titles"], 17)
        self.assertEqual(counts["available"], sum(book["available_copies"] for book in self.library.catalog()))
        self.assertTrue(popular and categories)
        with self.library.cursor() as cursor:
            cursor.execute("SHOW INDEX FROM loans")
            self.assertIn("idx_loans_reader_status", [row["Key_name"] for row in cursor.fetchall()])
            cursor.execute(
                "SELECT b.id FROM books b LEFT JOIN loans l ON b.id=l.book_id AND l.status='active' "
                "GROUP BY b.id,b.total_copies,b.available_copies "
                "HAVING b.total_copies-b.available_copies<>COUNT(l.id)"
            )
            self.assertEqual(cursor.fetchall(), ())

    def test_09_reader_form_and_pause_existing_session(self):
        admin = self.login("admin")
        username = "reader-web-test"
        response = self.post(
            admin, "/manage/readers/new", username=username, display_name="测试读者",
            password=DEMO_PASSWORD, enabled="1", loan_limit="4",
        )
        self.assertEqual(response.status_code, 302)
        reader_id = self.reader_id(username)
        reader = self.login(username)
        self.assertEqual(reader.get("/my-loans").status_code, 200)
        response = self.post(
            admin, f"/manage/readers/{reader_id}/edit", display_name="新名称",
            password="", loan_limit="3",
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.library.account(user_id=reader_id)["loan_limit"], 3)
        self.assertEqual(reader.get("/my-loans").status_code, 302)


if __name__ == "__main__":
    unittest.main()
