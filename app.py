import os
from contextlib import contextmanager
from datetime import date

import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, flash, redirect, render_template, request, session, url_for


app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "library-system-dev-key")


DB_CONFIG = {
    "dbname": os.getenv("DB_NAME", "library_system"),
    "user": os.getenv("DB_USER", "library_admin"),
    "password": os.getenv("DB_PASSWORD", "123456"),
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5432")),
}


@contextmanager
def get_db():
    conn = psycopg2.connect(**DB_CONFIG)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def fetch_all(sql, params=None):
    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params or ())
            return cur.fetchall()


def fetch_one(sql, params=None):
    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params or ())
            return cur.fetchone()


def execute(sql, params=None):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())


def next_id(cur, table, column):
    cur.execute(f"SELECT COALESCE(MAX({column}), 0) + 1 FROM {table}")
    return cur.fetchone()[0]


def current_user():
    if "user_id" not in session:
        return None
    return {
        "user_id": session["user_id"],
        "username": session["username"],
        "role": session["role"],
        "display_name": session.get("display_name", session["username"]),
        "reader_id": session.get("reader_id"),
    }


def require_login():
    user = current_user()
    if not user:
        flash("请先登录系统。", "warning")
        return redirect(url_for("login"))
    return None


def require_admin():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    if session.get("role") != "管理员":
        flash("当前功能仅管理员可用。", "warning")
        return redirect(url_for("dashboard"))
    return None


def require_reader():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    if session.get("role") != "普通用户":
        flash("当前功能仅普通用户可用。", "warning")
        return redirect(url_for("dashboard"))
    if not session.get("reader_id"):
        flash("当前账号没有关联读者信息。", "danger")
        return redirect(url_for("dashboard"))
    return None


def load_user_profile(user):
    if user["role"] == "管理员":
        profile = fetch_one(
            "SELECT admin_name AS display_name FROM admin WHERE user_id = %s",
            (user["user_id"],),
        )
    else:
        profile = fetch_one(
            "SELECT reader_id, reader_name AS display_name FROM reader WHERE user_id = %s",
            (user["user_id"],),
        )
    return profile or {}


@app.context_processor
def inject_user():
    return {"current_user": current_user()}


@app.route("/", methods=["GET"])
def index():
    if current_user():
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        user = fetch_one(
            """
            SELECT user_id, username, role
            FROM systemuser
            WHERE username = %s AND password = %s
            """,
            (username, password),
        )
        if not user:
            flash("用户名或密码错误。", "danger")
            return render_template("login.html")

        profile = load_user_profile(user)
        session.clear()
        session["user_id"] = user["user_id"]
        session["username"] = user["username"]
        session["role"] = user["role"]
        session["display_name"] = profile.get("display_name", user["username"])
        if "reader_id" in profile:
            session["reader_id"] = profile["reader_id"]
        flash(f"欢迎回来，{session['display_name']}。", "success")
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("已退出登录。", "success")
    return redirect(url_for("login"))


@app.route("/profile", methods=["GET", "POST"])
def profile():
    reader_redirect = require_reader()
    if reader_redirect:
        return reader_redirect

    reader = fetch_one(
        """
        SELECT r.reader_id, r.user_id, r.reader_name, r.gender, r.phone, u.username
        FROM reader r
        JOIN systemuser u ON r.user_id = u.user_id
        WHERE r.reader_id = %s
        """,
        (session["reader_id"],),
    )
    if not reader:
        flash("未找到个人信息。", "danger")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        reader_name = request.form.get("reader_name", "").strip()
        gender = request.form.get("gender", "").strip()
        phone = request.form.get("phone", "").strip()

        errors = []
        if not reader_name:
            errors.append("姓名不能为空。")
        if len(reader_name) > 50:
            errors.append("姓名不能超过 50 个字符。")
        if len(gender) > 10:
            errors.append("性别不能超过 10 个字符。")
        if len(phone) > 20:
            errors.append("联系方式不能超过 20 个字符。")

        if errors:
            for error in errors:
                flash(error, "danger")
            form_data = {
                **reader,
                "reader_name": reader_name,
                "gender": gender,
                "phone": phone,
            }
            return render_template("profile.html", reader=form_data)

        try:
            execute(
                """
                UPDATE reader
                SET reader_name = %s, gender = %s, phone = %s
                WHERE reader_id = %s
                """,
                (
                    reader_name,
                    gender or None,
                    phone or None,
                    session["reader_id"],
                ),
            )
        except psycopg2.Error as exc:
            flash(f"保存失败：{exc.pgerror or exc}", "danger")
            return render_template("profile.html", reader=reader)

        session["display_name"] = reader_name
        flash("个人信息已更新。", "success")
        return redirect(url_for("profile"))

    return render_template("profile.html", reader=reader)


@app.route("/dashboard")
def dashboard():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect

    stats = None
    if session.get("role") == "管理员":
        stats = {
            "books": fetch_one("SELECT COUNT(*) AS total FROM book")["total"],
            "readers": fetch_one("SELECT COUNT(*) AS total FROM reader")["total"],
            "borrows": fetch_one("SELECT COUNT(*) AS total FROM borrow")["total"],
            "unreturned": fetch_one(
                "SELECT COUNT(*) AS total FROM borrow WHERE borrow_status = %s",
                ("未归还",),
            )["total"],
        }
    recent_filter = ""
    recent_params = ()
    if session.get("role") != "管理员":
        recent_filter = "WHERE r.reader_id = %s"
        recent_params = (session.get("reader_id"),)

    recent = fetch_all(
        f"""
        SELECT b.borrow_id, bk.book_name, r.reader_id, r.reader_name, u.username,
               b.borrow_date,
               b.return_date, b.borrow_status
        FROM borrow b
        JOIN book bk ON b.book_id = bk.book_id
        JOIN reader r ON b.reader_id = r.reader_id
        JOIN systemuser u ON r.user_id = u.user_id
        {recent_filter}
        ORDER BY b.borrow_id DESC
        LIMIT 8
        """,
        recent_params,
    )
    return render_template("dashboard.html", stats=stats, recent=recent)


@app.route("/books")
def books():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    keyword = request.args.get("q", "").strip()
    if keyword:
        rows = fetch_all(
            """
            SELECT * FROM book
            WHERE CAST(book_id AS TEXT) = %s
               OR book_name ILIKE %s
               OR author ILIKE %s
            ORDER BY book_id
            """,
            (keyword, f"%{keyword}%", f"%{keyword}%"),
        )
    else:
        rows = fetch_all("SELECT * FROM book ORDER BY book_id")
    return render_template("books.html", books=rows, keyword=keyword)


@app.route("/books/add", methods=["POST"])
def add_book():
    admin_redirect = require_admin()
    if admin_redirect:
        return admin_redirect
    with get_db() as conn:
        with conn.cursor() as cur:
            book_id = next_id(cur, "book", "book_id")
            cur.execute(
                """
                INSERT INTO book(book_id, book_name, author, publisher, price, stock)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    book_id,
                    request.form["book_name"].strip(),
                    request.form["author"].strip(),
                    request.form.get("publisher", "").strip() or None,
                    request.form.get("price") or 0,
                    request.form.get("stock") or 0,
                ),
            )
    flash("图书已添加。", "success")
    return redirect(url_for("books"))


@app.route("/books/<int:book_id>/edit", methods=["POST"])
def edit_book(book_id):
    admin_redirect = require_admin()
    if admin_redirect:
        return admin_redirect
    execute(
        """
        UPDATE book
        SET book_name = %s, author = %s, publisher = %s, price = %s, stock = %s
        WHERE book_id = %s
        """,
        (
            request.form["book_name"].strip(),
            request.form["author"].strip(),
            request.form.get("publisher", "").strip() or None,
            request.form.get("price") or 0,
            request.form.get("stock") or 0,
            book_id,
        ),
    )
    flash("图书信息已更新。", "success")
    return redirect(url_for("books"))


@app.route("/books/<int:book_id>/delete", methods=["POST"])
def delete_book(book_id):
    admin_redirect = require_admin()
    if admin_redirect:
        return admin_redirect
    try:
        execute("DELETE FROM book WHERE book_id = %s", (book_id,))
        flash("图书已删除。", "success")
    except psycopg2.errors.ForeignKeyViolation:
        flash("该图书已有借阅记录，不能直接删除。", "danger")
    return redirect(url_for("books"))


@app.route("/readers")
def readers():
    admin_redirect = require_admin()
    if admin_redirect:
        return admin_redirect
    keyword = request.args.get("q", "").strip()
    if keyword:
        rows = fetch_all(
            """
            SELECT r.*, u.username, u.role
            FROM reader r
            JOIN systemuser u ON r.user_id = u.user_id
            WHERE CAST(r.reader_id AS TEXT) = %s
               OR r.reader_name ILIKE %s
               OR u.username ILIKE %s
            ORDER BY r.reader_id
            """,
            (keyword, f"%{keyword}%", f"%{keyword}%"),
        )
    else:
        rows = fetch_all(
            """
            SELECT r.*, u.username, u.role
            FROM reader r
            JOIN systemuser u ON r.user_id = u.user_id
            ORDER BY r.reader_id
            """
        )
    return render_template("readers.html", readers=rows, keyword=keyword)


@app.route("/readers/add", methods=["POST"])
def add_reader():
    admin_redirect = require_admin()
    if admin_redirect:
        return admin_redirect
    with get_db() as conn:
        with conn.cursor() as cur:
            user_id = next_id(cur, "systemuser", "user_id")
            reader_id = next_id(cur, "reader", "reader_id")
            cur.execute(
                """
                INSERT INTO systemuser(user_id, username, password, role)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    user_id,
                    request.form["username"].strip(),
                    request.form["password"].strip(),
                    "普通用户",
                ),
            )
            cur.execute(
                """
                INSERT INTO reader(reader_id, user_id, reader_name, gender, phone)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    reader_id,
                    user_id,
                    request.form["reader_name"].strip(),
                    request.form.get("gender", "").strip() or None,
                    request.form.get("phone", "").strip() or None,
                ),
            )
    flash("读者账号已添加。", "success")
    return redirect(url_for("readers"))


@app.route("/readers/<int:reader_id>/edit", methods=["POST"])
def edit_reader(reader_id):
    admin_redirect = require_admin()
    if admin_redirect:
        return admin_redirect
    execute(
        """
        UPDATE reader
        SET reader_name = %s, gender = %s, phone = %s
        WHERE reader_id = %s
        """,
        (
            request.form["reader_name"].strip(),
            request.form.get("gender", "").strip() or None,
            request.form.get("phone", "").strip() or None,
            reader_id,
        ),
    )
    flash("读者信息已更新。", "success")
    return redirect(url_for("readers"))


@app.route("/readers/<int:reader_id>/reset-password", methods=["POST"])
def reset_reader_password(reader_id):
    admin_redirect = require_admin()
    if admin_redirect:
        return admin_redirect
    reader = fetch_one(
        """
        SELECT r.user_id, r.reader_name, u.username
        FROM reader r
        JOIN systemuser u ON r.user_id = u.user_id
        WHERE r.reader_id = %s
        """,
        (reader_id,),
    )
    if not reader:
        flash("读者不存在。", "warning")
        return redirect(url_for("readers"))

    default_password = "123456"
    execute(
        "UPDATE systemuser SET password = %s WHERE user_id = %s",
        (default_password, reader["user_id"]),
    )
    flash(
        f"读者 {reader['reader_name']}（账号：{reader['username']}）的密码已重置为 {default_password}。",
        "success",
    )
    return redirect(url_for("readers"))


@app.route("/readers/<int:reader_id>/delete", methods=["POST"])
def delete_reader(reader_id):
    admin_redirect = require_admin()
    if admin_redirect:
        return admin_redirect
    reader = fetch_one("SELECT user_id FROM reader WHERE reader_id = %s", (reader_id,))
    if not reader:
        flash("读者不存在。", "warning")
        return redirect(url_for("readers"))
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM reader WHERE reader_id = %s", (reader_id,))
                cur.execute("DELETE FROM systemuser WHERE user_id = %s", (reader["user_id"],))
        flash("读者及其登录账号已删除。", "success")
    except psycopg2.errors.ForeignKeyViolation:
        flash("该读者已有借阅记录，不能直接删除。", "danger")
    return redirect(url_for("readers"))


@app.route("/borrows")
def borrows():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect

    keyword = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    params = []
    filters = []
    if session.get("role") != "管理员":
        filters.append("r.reader_id = %s")
        params.append(session.get("reader_id"))
    if status:
        filters.append("b.borrow_status = %s")
        params.append(status)
    if keyword:
        filters.append(
            """
            (bk.book_name ILIKE %s OR r.reader_name ILIKE %s OR u.username ILIKE %s
             OR CAST(b.borrow_id AS TEXT) = %s OR CAST(r.reader_id AS TEXT) = %s)
            """
        )
        params.extend([f"%{keyword}%", f"%{keyword}%", f"%{keyword}%", keyword, keyword])

    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    rows = fetch_all(
        f"""
        SELECT b.borrow_id, b.book_id, b.reader_id, bk.book_name, r.reader_name,
               u.username,
               b.borrow_date, b.return_date, b.borrow_status
        FROM borrow b
        JOIN book bk ON b.book_id = bk.book_id
        JOIN reader r ON b.reader_id = r.reader_id
        JOIN systemuser u ON r.user_id = u.user_id
        {where_sql}
        ORDER BY b.borrow_id DESC
        """,
        tuple(params),
    )
    books_rows = fetch_all("SELECT book_id, book_name, stock FROM book ORDER BY book_id")
    readers_rows = fetch_all(
        """
        SELECT r.reader_id, r.reader_name, u.username
        FROM reader r
        JOIN systemuser u ON r.user_id = u.user_id
        ORDER BY r.reader_id
        """
    )
    return render_template(
        "borrows.html",
        borrows=rows,
        books=books_rows,
        readers=readers_rows,
        keyword=keyword,
        status=status,
    )


@app.route("/borrows/add", methods=["POST"])
def add_borrow():
    admin_redirect = require_admin()
    if admin_redirect:
        return admin_redirect
    reader_id = request.form.get("reader_id")
    book_id = int(request.form["book_id"])
    if not reader_id:
        flash("请选择读者。", "danger")
        return redirect(url_for("borrows"))

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT stock FROM book WHERE book_id = %s FOR UPDATE", (book_id,))
            book = cur.fetchone()
            if not book:
                flash("图书不存在。", "danger")
                return redirect(url_for("borrows"))
            if book[0] <= 0:
                flash("库存不足，无法借阅。", "danger")
                return redirect(url_for("borrows"))
            borrow_id = next_id(cur, "borrow", "borrow_id")
            cur.execute(
                """
                INSERT INTO borrow(borrow_id, book_id, reader_id, borrow_date, return_date, borrow_status)
                VALUES (%s, %s, %s, %s, NULL, %s)
                """,
                (borrow_id, book_id, reader_id, date.today(), "未归还"),
            )
            cur.execute("UPDATE book SET stock = stock - 1 WHERE book_id = %s", (book_id,))
    flash("借阅成功，库存已同步减少。", "success")
    return redirect(url_for("borrows"))


@app.route("/borrows/<int:borrow_id>/return", methods=["POST"])
def return_borrow(borrow_id):
    admin_redirect = require_admin()
    if admin_redirect:
        return admin_redirect
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT borrow_id, book_id, reader_id, borrow_status
                FROM borrow
                WHERE borrow_id = %s
                FOR UPDATE
                """,
                (borrow_id,),
            )
            row = cur.fetchone()
            if not row:
                flash("借阅记录不存在。", "danger")
                return redirect(url_for("borrows"))
            if row[3] == "已归还":
                flash("该图书已经归还。", "warning")
                return redirect(url_for("borrows"))
            cur.execute(
                """
                UPDATE borrow
                SET return_date = %s, borrow_status = %s
                WHERE borrow_id = %s
                """,
                (date.today(), "已归还", borrow_id),
            )
            cur.execute("UPDATE book SET stock = stock + 1 WHERE book_id = %s", (row[1],))
    flash("归还成功，库存已同步增加。", "success")
    return redirect(url_for("borrows"))


@app.route("/borrows/<int:borrow_id>/delete", methods=["POST"])
def delete_borrow(borrow_id):
    admin_redirect = require_admin()
    if admin_redirect:
        return admin_redirect
    try:
        execute("DELETE FROM borrow WHERE borrow_id = %s", (borrow_id,))
        flash("借阅记录已删除。", "success")
    except psycopg2.Error as exc:
        flash(f"删除失败：{exc.pgerror or exc}", "danger")
    return redirect(url_for("borrows"))


if __name__ == "__main__":
    app.run(debug=True)
