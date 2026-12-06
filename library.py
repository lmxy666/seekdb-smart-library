from contextlib import contextmanager
from pathlib import Path

import pylibseekdb
import pymysql


SQL_DIR = Path(__file__).with_name("sql")
DB_NAME = "smart_library"
BOOK_SELECT = """
    SELECT b.id,b.code,b.title,b.summary,b.topics,b.total_copies,b.available_copies,
           b.is_public,b.archived_at,b.category_id,c.name AS category,
           COALESCE(names.author_names,'') AS authors
"""
BOOK_FROM = """
    FROM books b JOIN categories c ON c.id=b.category_id
    LEFT JOIN (
        SELECT ba.book_id, GROUP_CONCAT(a.name ORDER BY ba.author_order SEPARATOR '、') AS author_names
        FROM book_authors ba JOIN authors a ON a.id=ba.author_id
        GROUP BY ba.book_id
    ) names ON names.book_id=b.id
"""
LOAN_SELECT = """
    SELECT l.id,l.book_id,l.reader_id,l.borrowed_at,l.due_at,l.closed_at,l.status,l.renewal_count,
           b.title,b.code,u.display_name AS reader_name,u.username,
           (l.status='active' AND l.due_at<CURRENT_TIMESTAMP) AS overdue
    FROM loans l JOIN books b ON b.id=l.book_id JOIN users u ON u.id=l.reader_id
"""
REFERENCE_LIMITS = {"authors": 80, "categories": 60}


class BusinessError(Exception):
    pass


class Library:
    def __init__(self, data_dir, embedding):
        data_dir = Path(data_dir)
        data_dir.mkdir(parents=True, exist_ok=True)
        self.runtime = pylibseekdb.open(str(data_dir / "seekdb"))
        self.embedding = embedding

    def close(self):
        self.runtime.close()

    @contextmanager
    def cursor(self, *, write=False, database=DB_NAME):
        with pymysql.connect(
            database=database,
            charset="utf8mb4",
            autocommit=not write,
            cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=8,
            read_timeout=25,
            write_timeout=25,
            **self.runtime.connection_options(),
        ) as connection:
            if write:
                connection.begin()
            try:
                with connection.cursor() as cursor:
                    yield cursor
                if write:
                    connection.commit()
            except BaseException:
                if write:
                    connection.rollback()
                raise

    @staticmethod
    def _run_sql(cursor, filename):
        for statement in (SQL_DIR / filename).read_text(encoding="utf-8").split(";"):
            if statement.strip():
                cursor.execute(statement)

    def initialize(self):
        with self.cursor(database=None) as cursor:
            cursor.execute("CREATE DATABASE IF NOT EXISTS smart_library CHARACTER SET utf8mb4")
        with self.cursor() as cursor:
            self._run_sql(cursor, "schema.sql")
        with self.cursor(write=True) as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM users")
            if cursor.fetchone()["n"] == 0:
                self._run_sql(cursor, "seed.sql")
            cursor.execute(
                "SELECT id,title,summary,topics FROM books "
                "WHERE is_public=1 AND archived_at IS NULL AND embedding IS NULL ORDER BY id"
            )
            books = cursor.fetchall()
            vectors = self.embedding.books(books)
            if books:
                cursor.executemany(
                    "UPDATE books SET embedding=%s WHERE id=%s",
                    [(vector, book["id"]) for book, vector in zip(books, vectors, strict=True)],
                )

    def account(self, *, user_id=None, username=None):
        with self.cursor() as cursor:
            if user_id is not None:
                cursor.execute("SELECT * FROM users WHERE id=%s", (user_id,))
            else:
                cursor.execute("SELECT * FROM users WHERE username=%s", (username,))
            return cursor.fetchone()

    def reference(self, table):
        if table not in REFERENCE_LIMITS:
            raise ValueError("Invalid reference table")
        with self.cursor() as cursor:
            cursor.execute(f"SELECT id,name FROM {table} ORDER BY id")
            return cursor.fetchall()

    def change_reference(self, table, action, record_id, name):
        if table not in REFERENCE_LIMITS:
            raise ValueError("Invalid reference table")
        with self.cursor(write=True) as cursor:
            if action == "create":
                cursor.execute(f"INSERT INTO {table}(name) VALUES (%s)", (name,))
                return
            cursor.execute(f"SELECT id FROM {table} WHERE id=%s FOR UPDATE", (record_id,))
            if not cursor.fetchone():
                raise BusinessError("这条资料已不存在，请刷新后重试。")
            if action == "update":
                cursor.execute(f"UPDATE {table} SET name=%s WHERE id=%s", (name, record_id))
            else:
                cursor.execute(f"DELETE FROM {table} WHERE id=%s", (record_id,))

    def catalog(self, *, query="", mode="keyword", category=None, available=False, admin=False):
        conditions = ["1=1"]
        filters = []
        semantic = bool(query and mode == "semantic")
        select = BOOK_SELECT
        args = []
        if not admin:
            conditions.extend(["b.is_public=1", "b.archived_at IS NULL"])
        if category is not None:
            conditions.append("b.category_id=%s")
            filters.append(category)
        if available:
            conditions.append("b.available_copies>0")
        if semantic:
            args.append(self.embedding.query(query))
            select += ", l2_distance(b.embedding,%s) AS distance "
            conditions.append("b.embedding IS NOT NULL")
            order = "distance ASC,b.id ASC LIMIT 8"
        else:
            if query:
                keyword = "%" + query.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
                conditions.append(
                    "(b.title LIKE %s ESCAPE '!' OR b.code LIKE %s ESCAPE '!' "
                    "OR names.author_names LIKE %s ESCAPE '!' OR b.topics LIKE %s ESCAPE '!' "
                    "OR b.summary LIKE %s ESCAPE '!')"
                )
                filters.extend([keyword] * 5)
            order = "b.archived_at IS NOT NULL,b.id"
        with self.cursor() as cursor:
            cursor.execute(
                select + BOOK_FROM + " WHERE " + " AND ".join(conditions) + " ORDER BY " + order,
                args + filters,
            )
            return cursor.fetchall()

    def get_book(self, book_id, *, public_only=False):
        condition = "b.id=%s"
        if public_only:
            condition += " AND b.is_public=1 AND b.archived_at IS NULL"
        with self.cursor() as cursor:
            cursor.execute(BOOK_SELECT + BOOK_FROM + " WHERE " + condition, (book_id,))
            book = cursor.fetchone()
            if book:
                cursor.execute(
                    "SELECT author_id FROM book_authors WHERE book_id=%s ORDER BY author_order", (book_id,)
                )
                book["author_ids"] = [row["author_id"] for row in cursor.fetchall()]
            return book

    def save_book(self, form, book_id=None):
        vector = self.embedding.books([form])[0] if form["is_public"] else None
        copy_total = form["total_copies"]
        with self.cursor(write=True) as cursor:
            available = copy_total
            if book_id is not None:
                cursor.execute("SELECT * FROM books WHERE id=%s FOR UPDATE", (book_id,))
                book = cursor.fetchone()
                if not book or book["archived_at"] is not None:
                    raise BusinessError("这本书已下架或不存在。")
                active_copies = book["total_copies"] - book["available_copies"]
                if copy_total < active_copies:
                    raise BusinessError(f"仍有 {active_copies} 册在借，馆藏总数不能低于这个数量。")
                available -= active_copies
            values = (
                form["code"], form["title"], form["category_id"], form["summary"], form["topics"],
                copy_total, available, form["is_public"], vector,
            )
            if book_id is None:
                cursor.execute(
                    "INSERT INTO books(code,title,category_id,summary,topics,total_copies,"
                    "available_copies,is_public,embedding) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    values,
                )
                book_id = cursor.lastrowid
            else:
                cursor.execute(
                    "UPDATE books SET code=%s,title=%s,category_id=%s,summary=%s,topics=%s,"
                    "total_copies=%s,available_copies=%s,is_public=%s,embedding=%s WHERE id=%s",
                    (*values, book_id),
                )
                cursor.execute("DELETE FROM book_authors WHERE book_id=%s", (book_id,))
            cursor.executemany(
                "INSERT INTO book_authors(book_id,author_id,author_order) VALUES (%s,%s,%s)",
                [(book_id, author_id, i) for i, author_id in enumerate(form["author_ids"], 1)],
            )
            return book_id

    def remove_book(self, book_id):
        with self.cursor(write=True) as cursor:
            cursor.execute("SELECT * FROM books WHERE id=%s FOR UPDATE", (book_id,))
            book = cursor.fetchone()
            if not book or book["archived_at"] is not None:
                raise BusinessError("这本书已下架或不存在。")
            if book["total_copies"] != book["available_copies"]:
                raise BusinessError("这本书仍有在借记录，请先处理借阅再下架。")
            cursor.execute("SELECT id FROM loans WHERE book_id=%s LIMIT 1", (book_id,))
            if cursor.fetchone():
                cursor.execute(
                    "UPDATE books SET archived_at=CURRENT_TIMESTAMP,is_public=0,embedding=NULL WHERE id=%s",
                    (book_id,),
                )
                return "图书已下架，历史借阅记录保留。"
            cursor.execute("DELETE FROM book_authors WHERE book_id=%s", (book_id,))
            cursor.execute("DELETE FROM books WHERE id=%s", (book_id,))
            return "图书已删除。"

    def readers(self):
        with self.cursor() as cursor:
            cursor.execute(
                "SELECT u.id,u.username,u.display_name,u.enabled,u.loan_limit,"
                "(SELECT COUNT(*) FROM loans l WHERE l.reader_id=u.id AND l.status='active') AS active_loans "
                "FROM users u WHERE u.role='reader' ORDER BY u.id"
            )
            return cursor.fetchall()

    def save_reader(self, form, user_id=None):
        with self.cursor(write=True) as cursor:
            if user_id is None:
                cursor.execute(
                    "INSERT INTO users(username,display_name,password_hash,role,enabled,loan_limit) "
                    "VALUES (%s,%s,%s,'reader',%s,%s)",
                    (form["username"], form["display_name"], form["password_hash"], form["enabled"], form["loan_limit"]),
                )
                return
            cursor.execute("SELECT id FROM users WHERE role='reader' AND id=%s FOR UPDATE", (user_id,))
            if not cursor.fetchone():
                raise BusinessError("找不到该读者。")
            if form["password_hash"]:
                cursor.execute(
                    "UPDATE users SET password_hash=%s WHERE id=%s", (form["password_hash"], user_id)
                )
            cursor.execute(
                "UPDATE users SET display_name=%s,enabled=%s,loan_limit=%s WHERE id=%s",
                (form["display_name"], form["enabled"], form["loan_limit"], user_id),
            )

    def loans(self, *, reader_id=None, status="all", query=""):
        conditions = ["1=1"]
        args = []
        if reader_id is not None:
            conditions.append("l.reader_id=%s")
            args.append(reader_id)
        if status == "overdue":
            conditions.append("l.status='active' AND l.due_at<CURRENT_TIMESTAMP")
        elif status != "all":
            conditions.append("l.status=%s")
            args.append(status)
        if query:
            term = "%" + query.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
            conditions.append(
                "(b.title LIKE %s ESCAPE '!' OR b.code LIKE %s ESCAPE '!' "
                "OR u.username LIKE %s ESCAPE '!' OR u.display_name LIKE %s ESCAPE '!')"
            )
            args.extend([term] * 4)
        with self.cursor() as cursor:
            cursor.execute(LOAN_SELECT + " WHERE " + " AND ".join(conditions) + " ORDER BY l.id DESC", args)
            return cursor.fetchall()

    def borrow(self, book_id, reader_id, admin_id):
        with self.cursor(write=True) as cursor:
            cursor.execute(
                "SELECT id,enabled,loan_limit FROM users WHERE id=%s AND role='reader' FOR UPDATE",
                (reader_id,),
            )
            reader = cursor.fetchone()
            if not reader or not reader["enabled"]:
                raise BusinessError("该读者不存在或借阅资格已暂停。")
            cursor.execute("SELECT * FROM books WHERE id=%s FOR UPDATE", (book_id,))
            book = cursor.fetchone()
            if not book or book["archived_at"] is not None or not book["is_public"]:
                raise BusinessError("找不到可流通的图书。")
            cursor.execute(
                "SELECT book_id,(due_at<CURRENT_TIMESTAMP) AS overdue FROM loans "
                "WHERE reader_id=%s AND status='active'",
                (reader_id,),
            )
            active = cursor.fetchall()
            if any(row["book_id"] == book_id for row in active):
                raise BusinessError("这位读者已有该书的在借记录，请先归还。")
            if any(row["overdue"] for row in active):
                raise BusinessError("读者有逾期未还图书，请先处理逾期借阅。")
            if len(active) >= reader["loan_limit"]:
                raise BusinessError("已达到该读者的借阅上限。")
            if book["available_copies"] < 1:
                raise BusinessError("库存不足，当前没有可借副本。")
            cursor.execute("UPDATE books SET available_copies=available_copies-1 WHERE id=%s", (book_id,))
            cursor.execute(
                "INSERT INTO loans(book_id,reader_id,opened_by,due_at) "
                "VALUES (%s,%s,%s,CURRENT_TIMESTAMP + INTERVAL 14 DAY)",
                (book_id, reader_id, admin_id),
            )
            return cursor.lastrowid

    def change_loan(self, loan_id, action, admin_id):
        with self.cursor(write=True) as cursor:
            cursor.execute("SELECT reader_id,book_id FROM loans WHERE id=%s", (loan_id,))
            link = cursor.fetchone()
            if not link:
                raise BusinessError("找不到这条借阅记录。")
            cursor.execute("SELECT enabled FROM users WHERE id=%s FOR UPDATE", (link["reader_id"],))
            reader = cursor.fetchone()
            cursor.execute("SELECT id,is_public FROM books WHERE id=%s FOR UPDATE", (link["book_id"],))
            book = cursor.fetchone()
            cursor.execute(
                "SELECT status,renewal_count,(due_at<CURRENT_TIMESTAMP) AS overdue FROM loans "
                "WHERE id=%s FOR UPDATE",
                (loan_id,),
            )
            loan = cursor.fetchone()
            if loan["status"] != "active":
                raise BusinessError("该记录已经办结，请勿重复操作。")
            if action == "renew":
                if loan["overdue"]:
                    raise BusinessError("逾期图书无法续借，请先办理归还。")
                if not reader["enabled"] or not book["is_public"]:
                    raise BusinessError("读者或图书当前不具备续借资格。")
                if loan["renewal_count"] >= 2:
                    raise BusinessError("该借阅已经续借两次。")
                cursor.execute(
                    "UPDATE loans SET due_at=due_at + INTERVAL 7 DAY,renewal_count=renewal_count+1 WHERE id=%s",
                    (loan_id,),
                )
                return book["id"]
            cursor.execute(
                "UPDATE loans SET status=%s,closed_at=CURRENT_TIMESTAMP,closed_by=%s WHERE id=%s",
                (action, admin_id, loan_id),
            )
            if action == "returned":
                cursor.execute("UPDATE books SET available_copies=available_copies+1 WHERE id=%s", (book["id"],))
            else:
                cursor.execute("UPDATE books SET total_copies=total_copies-1 WHERE id=%s", (book["id"],))
            return book["id"]

    def dashboard(self):
        with self.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS titles,COALESCE(SUM(total_copies),0) AS copies,"
                "COALESCE(SUM(CASE WHEN is_public=1 THEN available_copies ELSE 0 END),0) AS available "
                "FROM books WHERE archived_at IS NULL"
            )
            counts = cursor.fetchone()
            cursor.execute(
                "SELECT COUNT(*) AS total,COALESCE(SUM(status='active'),0) AS active,"
                "COALESCE(SUM(status='active' AND due_at<CURRENT_TIMESTAMP),0) AS overdue FROM loans"
            )
            counts.update(cursor.fetchone())
            cursor.execute("SELECT COUNT(*) AS readers FROM users WHERE role='reader' AND enabled=1")
            counts.update(cursor.fetchone())
            cursor.execute(
                "SELECT b.id,b.title,b.code,COUNT(l.id) AS loan_count FROM books b "
                "JOIN loans l ON l.book_id=b.id GROUP BY b.id,b.title,b.code "
                "ORDER BY loan_count DESC,b.code LIMIT 6"
            )
            popular = cursor.fetchall()
            cursor.execute(
                "SELECT c.name,COUNT(b.id) AS titles,COALESCE(SUM(b.total_copies),0) AS copies,"
                "COALESCE(SUM(CASE WHEN b.is_public=1 THEN b.available_copies ELSE 0 END),0) AS available "
                "FROM categories c LEFT JOIN books b ON b.category_id=c.id AND b.archived_at IS NULL "
                "GROUP BY c.id,c.name ORDER BY c.id"
            )
            categories = cursor.fetchall()
        return counts, popular, categories
