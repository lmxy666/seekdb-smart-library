import argparse
from datetime import timedelta
from functools import wraps
import hmac
import os
from pathlib import Path
import re
import secrets

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
import pymysql
from werkzeug.security import check_password_hash, generate_password_hash

from embeddings import BookEmbedding
from library import BusinessError, Library, REFERENCE_LIMITS


LOAN_LABELS = {"all": "全部状态", "active": "在借", "overdue": "逾期", "returned": "已归还", "lost": "丢失", "damaged": "损坏"}


def require_login(role=None):
    def decorate(view):
        @wraps(view)
        def guarded(*args, **kwargs):
            if not g.user:
                return redirect(url_for("login"))
            if role and g.user["role"] != role:
                abort(403)
            return view(*args, **kwargs)
        return guarded
    return decorate


def text_field(name, label, maximum, *, required=True):
    value = request.form.get(name, "").strip()
    if required and not value:
        raise BusinessError(f"请填写{label}。")
    if len(value) > maximum:
        raise BusinessError(f"{label}最多填写 {maximum} 个字符。")
    return value


def number(value, label, low=1, high=2_147_483_647):
    try:
        result = int(value)
    except (ValueError, TypeError):
        raise BusinessError(f"请选择或填写有效的{label}。") from None
    if not low <= result <= high:
        raise BusinessError(f"{label}须在 {low} 至 {high} 之间。")
    return result


def catalog_filters(default_mode, *, allow_semantic=True):
    query = request.args.get("q", "").strip()[:200]
    mode = request.args.get("mode", default_mode)
    if mode not in ("semantic", "keyword") or not allow_semantic:
        mode = "keyword"
    category = request.args.get("category", type=int)
    return query, mode, category, request.args.get("available") == "1"


def library_error(error):
    if isinstance(error, BusinessError):
        return str(error)
    code = error.args[0]
    return {
        1062: "该编号、账号或名称已存在，请使用不同的值。",
        1451: "已有记录引用这条资料，请先处理关联记录。",
        1452: "所选关联资料已不存在，请刷新页面后重选。",
        3819: "数据违反数据库约束，请检查填写内容。",
        1205: "这笔业务正在被其他操作处理，请重试。",
        1213: "库存刚被更新，请刷新后重试。",
    }.get(code, "数据库操作失败，请检查输入或稍后重试。")


def session_secret(data_dir):
    path = data_dir / "session.key"
    try:
        with path.open("x", encoding="ascii") as file:
            path.chmod(0o600)
            file.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    return path.read_text(encoding="ascii").strip()


def create_app(config=None):
    app = Flask(__name__)
    home = Path.home() / "seekdb-labs"
    app.config.update(
        DATA_DIR=os.environ.get("LIBRARY_DATA_DIR", str(home / "library" / "runtime")),
        MODEL_DIR=os.environ.get("LIBRARY_MODEL_DIR", str(home / "models" / "bge-small-zh-v1.5")),
        MAX_CONTENT_LENGTH=64 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    )
    if config:
        app.config.update(config)
    data_dir = Path(app.config["DATA_DIR"]).expanduser()
    data_dir.mkdir(parents=True, exist_ok=True)
    app.secret_key = app.config.get("SECRET_KEY") or session_secret(data_dir)
    library = Library(data_dir, BookEmbedding(app.config["MODEL_DIR"]))
    try:
        library.initialize()
    except BaseException:
        library.close()
        raise
    app.extensions["library"] = library

    @app.before_request
    def load_account():
        g.user = library.account(user_id=session["user_id"]) if "user_id" in session else None
        if g.user and not g.user["enabled"]:
            session.clear()
            g.user = None
        if request.method == "POST":
            expected = session.get("csrf_token", "")
            provided = request.form.get("csrf_token", "")
            if not expected or not hmac.compare_digest(expected.encode(), provided.encode()):
                abort(400, description="表单已过期，请刷新页面后重试。")

    @app.context_processor
    def common():
        def csrf_token():
            if "csrf_token" not in session:
                session["csrf_token"] = secrets.token_urlsafe(24)
            return session["csrf_token"]
        return {"csrf_token": csrf_token, "loan_labels": LOAN_LABELS}

    @app.template_filter("date")
    def date_format(value):
        return value.strftime("%Y-%m-%d") if value else "—"

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def show_error(error):
        messages = {
            400: error.description,
            403: "当前账号没有执行此操作的权限。",
            404: "未找到这条记录或页面。",
            413: "提交内容过长，请缩短后再试。",
        }
        return render_template("error.html", message=messages[error.code], code=error.code), error.code

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user:
            return redirect(url_for("catalog"))
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            user = library.account(username=username) if 0 < len(username) <= 32 else None
            if user and user["enabled"] and 0 < len(password) <= 128 and check_password_hash(user["password_hash"], password):
                session.clear()
                session["user_id"] = user["id"]
                session.permanent = True
                return redirect(url_for("dashboard" if user["role"] == "admin" else "catalog"))
            flash("账号、密码不正确，或账号已停用。", "error")
            return render_template("login.html"), 401
        return render_template("login.html")

    @app.post("/logout")
    @require_login()
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/")
    @require_login()
    def catalog():
        query, mode, category, available = catalog_filters("semantic")
        books = library.catalog(query=query, mode=mode, category=category, available=available)
        return render_template(
            "catalog.html", books=books, query=query, mode=mode, category=category,
            available=available, categories=library.reference("categories"),
        )

    @app.get("/books/<int:book_id>")
    @require_login()
    def book_detail(book_id):
        book = library.get_book(book_id, public_only=True)
        if book is None:
            abort(404)
        return render_template("book_detail.html", book=book)

    @app.get("/my-loans")
    @require_login("reader")
    def my_loans():
        status = request.args.get("status", "all")
        if status not in LOAN_LABELS:
            status = "all"
        return render_template(
            "loans.html", records=library.loans(reader_id=g.user["id"], status=status),
            status=status, query="", management=False,
        )

    @app.get("/manage")
    @require_login("admin")
    def dashboard():
        counts, popular, categories = library.dashboard()
        return render_template(
            "dashboard.html", counts=counts, popular=popular, categories=categories,
            overdue=library.loans(status="overdue")[:6],
        )

    @app.get("/manage/books")
    @require_login("admin")
    def manage_books():
        query, _, category, _ = catalog_filters("keyword", allow_semantic=False)
        return render_template(
            "manage_books.html", books=library.catalog(query=query, category=category, admin=True),
            query=query, category=category, categories=library.reference("categories"),
        )

    @app.route("/manage/books/new", methods=["GET", "POST"])
    @app.route("/manage/books/<int:book_id>/edit", methods=["GET", "POST"])
    @require_login("admin")
    def book_form(book_id=None):
        book = library.get_book(book_id) if book_id is not None else None
        if book_id is not None and (not book or book["archived_at"]):
            abort(404)
        if request.method == "POST":
            try:
                author_ids = list(dict.fromkeys(
                    number(value, "作者") for value in request.form.getlist("author_ids")
                ))
                if not 1 <= len(author_ids) <= 12:
                    raise BusinessError("请选择 1 至 12 位作者。")
                form = {
                    "code": text_field("code", "图书编号", 24),
                    "title": text_field("title", "书名", 160),
                    "category_id": number(request.form.get("category_id"), "类别"),
                    "summary": text_field("summary", "图书简介", 1600),
                    "topics": text_field("topics", "主题", 180, required=False),
                    "total_copies": number(request.form.get("total_copies"), "馆藏册数", 0, 9999),
                    "author_ids": author_ids,
                    "is_public": int(request.form.get("is_public") == "1"),
                }
                library.save_book(form, book_id)
            except (BusinessError, pymysql.MySQLError) as error:
                flash(library_error(error), "error")
                selected = [int(value) for value in request.form.getlist("author_ids") if re.fullmatch(r"[0-9]{1,10}", value)]
                return render_template(
                    "book_form.html", book=book, values=request.form, selected=selected,
                    categories=library.reference("categories"), authors=library.reference("authors"),
                ), 400
            flash("图书已保存。", "success")
            return redirect(url_for("manage_books"))
        return render_template(
            "book_form.html", book=book, values=book or {"is_public": 1, "total_copies": 1},
            selected=book["author_ids"] if book else [],
            categories=library.reference("categories"), authors=library.reference("authors"),
        )

    @app.post("/manage/books/<int:book_id>/remove")
    @require_login("admin")
    def remove_book(book_id):
        try:
            flash(library.remove_book(book_id), "success")
        except (BusinessError, pymysql.MySQLError) as error:
            flash(library_error(error), "error")
        return redirect(url_for("manage_books"))

    @app.get("/manage/readers")
    @require_login("admin")
    def manage_readers():
        return render_template("readers.html", readers=library.readers())

    @app.route("/manage/readers/new", methods=["GET", "POST"])
    @app.route("/manage/readers/<int:user_id>/edit", methods=["GET", "POST"])
    @require_login("admin")
    def reader_form(user_id=None):
        reader = library.account(user_id=user_id) if user_id is not None else None
        if user_id is not None and (not reader or reader["role"] != "reader"):
            abort(404)
        if request.method == "POST":
            try:
                username = reader["username"] if reader else text_field("username", "账号", 32)
                if not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}", username):
                    raise BusinessError("账号须为 3 至 32 位字母、数字、点、下划线或连字符。")
                password = request.form.get("password", "")
                if (not reader or password) and not 8 <= len(password) <= 128:
                    raise BusinessError("密码须为 8 至 128 个字符。")
                form = {
                    "username": username,
                    "display_name": text_field("display_name", "姓名", 80),
                    "password_hash": generate_password_hash(password) if password else "",
                    "enabled": int(request.form.get("enabled") == "1"),
                    "loan_limit": number(request.form.get("loan_limit"), "借阅上限", 0, 20),
                }
                library.save_reader(form, user_id)
            except (BusinessError, pymysql.MySQLError) as error:
                flash(library_error(error), "error")
                return render_template("reader_form.html", reader=reader, values=request.form), 400
            flash("读者信息已保存。", "success")
            return redirect(url_for("manage_readers"))
        return render_template("reader_form.html", reader=reader, values=reader or {"enabled": 1, "loan_limit": 5})

    @app.get("/manage/loans")
    @require_login("admin")
    def manage_loans():
        status = request.args.get("status", "all")
        if status not in LOAN_LABELS:
            status = "all"
        query = request.args.get("q", "").strip()[:200]
        books = library.catalog()
        book_id = request.args.get("book", type=int)
        return render_template(
            "loans.html", records=library.loans(status=status, query=query), status=status, query=query,
            management=True, books=books, readers=library.readers(),
            selected_book=next((book for book in books if book["id"] == book_id), None),
            selected_reader=request.args.get("reader", type=int),
        )

    @app.post("/manage/loans/borrow")
    @require_login("admin")
    def borrow():
        book_id = reader_id = None
        try:
            book_id = number(request.form.get("book_id"), "图书")
            reader_id = number(request.form.get("reader_id"), "读者")
            loan_id = library.borrow(book_id, reader_id, g.user["id"])
            flash(f"借阅已登记，编号为 #{loan_id}，借期 14 天。", "success")
        except (BusinessError, pymysql.MySQLError) as error:
            flash(library_error(error), "error")
        return redirect(url_for("manage_loans", book=book_id, reader=reader_id))

    @app.post("/manage/loans/<int:loan_id>/action")
    @require_login("admin")
    def loan_action(loan_id):
        action = request.form.get("action")
        messages = {"renew": "续借成功，应还日期已延长 7 天。", "returned": "归还成功，可借库存已更新。", "lost": "已登记丢失，馆藏数量已更新。", "damaged": "已登记损坏，馆藏数量已更新。"}
        if action not in messages:
            abort(400, description="请选择有效的借阅操作。")
        book_id = None
        try:
            book_id = library.change_loan(loan_id, action, g.user["id"])
            flash(messages[action], "success")
        except (BusinessError, pymysql.MySQLError) as error:
            flash(library_error(error), "error")
        return redirect(url_for("manage_loans", book=book_id))

    @app.get("/manage/reference")
    @require_login("admin")
    def references():
        return render_template(
            "references.html", categories=library.reference("categories"), authors=library.reference("authors"),
        )

    @app.post("/manage/reference/<kind>")
    @require_login("admin")
    def change_reference(kind):
        action = request.form.get("action")
        if kind not in REFERENCE_LIMITS or action not in ("create", "update", "delete"):
            abort(400, description="请选择有效的资料操作。")
        try:
            record_id = None if action == "create" else number(request.form.get("record_id"), "记录")
            name = "" if action == "delete" else text_field("name", "名称", REFERENCE_LIMITS[kind])
            library.change_reference(kind, action, record_id, name)
            flash("基础资料已更新。", "success")
        except (BusinessError, pymysql.MySQLError) as error:
            flash(library_error(error), "error")
        return redirect(url_for("references") + ("#authors" if kind == "authors" else "#categories"))

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="在本机运行智能图书馆")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--init-only", action="store_true")
    options = parser.parse_args()
    app = create_app()
    try:
        if options.init_only:
            print("SeekDB 已初始化，演示馆藏向量已就绪。", flush=True)
        else:
            app.run(host="127.0.0.1", port=options.port, use_reloader=False, threaded=True)
    finally:
        app.extensions["library"].close()
