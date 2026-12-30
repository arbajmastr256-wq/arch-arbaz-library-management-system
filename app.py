"""
app.py
------
Library Management System - Flask backend.

Run:
    python app.py
Then open http://127.0.0.1:5000
"""

import os
from datetime import date, datetime, timedelta
from functools import wraps

from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, abort)
from werkzeug.security import generate_password_hash, check_password_hash

import database as _db
from database import get_db, close_db, init_database

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "library-dev-secret-change-me")

# Loan rules (easily configurable)
LOAN_DAYS = 14
FINE_PER_DAY = 2.0   # late fee per day (currency units)

# Register DB teardown + one-time schema init
app.teardown_appcontext(close_db)


def ensure_db():
    """Create DB/tables/sample data on first run."""
    if not app.config.get("_db_ready"):
        init_database()
        app.config["_db_ready"] = True


# ----------------------------------------------------------------------
# Helpers / decorators
# ----------------------------------------------------------------------

def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        ensure_db()
        if "admin_id" not in session:
            flash("Please log in as administrator.", "warning")
            return redirect(url_for("admin_login"))
        return view(*args, **kwargs)
    return wrapped


def student_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        ensure_db()
        if "student_id" not in session:
            flash("Please log in as a student.", "warning")
            return redirect(url_for("student_login"))
        return view(*args, **kwargs)
    return wrapped


def get_current_student():
    if "student_id" not in session:
        return None
    cur = get_db().cursor(dictionary=True)
    cur.execute("SELECT * FROM students WHERE student_id=%s", (session["student_id"],))
    row = cur.fetchone()
    cur.close()
    return row


def sql_frag():
    """Return (curdate_expr, days_left_expr) for the active backend.
    Must be called after get_db()/ensure_db() has resolved the backend."""
    if _db.DB_BACKEND == "sqlite":
        return "date('now')", "CAST(julianday(i.due_date)-julianday(date('now')) AS INTEGER)"
    return "CURDATE()", "DATEDIFF(i.due_date, CURDATE())"


def norm_row(row):
    """Convert a DB row (dict or sqlite3.Row) to a plain dict with
    date/datetime values normalized to ISO strings for templates."""
    out = {}
    for k, v in dict(row).items():
        if isinstance(v, (date, datetime)):
            v = v.isoformat()
        out[k] = v
    return out


def norm_rows(rows):
    return [norm_row(r) for r in rows]


def compute_late_fee(issue_date, due_date, return_date):
    """Return (late_days, late_fee) for a return."""
    d_issue = date.fromisoformat(str(issue_date))
    d_due = date.fromisoformat(str(due_date))
    d_ret = date.fromisoformat(str(return_date))
    late_days = max(0, (d_ret - d_due).days)
    return late_days, round(late_days * FINE_PER_DAY, 2)


# ----------------------------------------------------------------------
# Public / auth routes
# ----------------------------------------------------------------------

@app.route("/")
def index():
    if "admin_id" in session:
        return redirect(url_for("admin_dashboard"))
    if "student_id" in session:
        return redirect(url_for("student_dashboard"))
    return redirect(url_for("admin_login"))


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        ensure_db()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        cur = get_db().cursor(dictionary=True)
        # Parameterized query -> SQL-injection safe
        cur.execute("SELECT * FROM admin WHERE email=%s", (email,))
        admin = cur.fetchone()
        cur.close()
        if admin and check_password_hash(admin["password"], password):
            session.clear()
            session["admin_id"] = admin["admin_id"]
            session["admin_name"] = admin["name"]
            flash(f"Welcome back, {admin['name']}!", "success")
            return redirect(url_for("admin_dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("admin_login.html")


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin_id", None)
    session.pop("admin_name", None)
    flash("You have been logged out.", "info")
    return redirect(url_for("admin_login"))


@app.route("/student/register", methods=["GET", "POST"])
def student_register():
    if request.method == "POST":
        ensure_db()
        data = {
            "name": request.form.get("name", "").strip(),
            "email": request.form.get("email", "").strip().lower(),
            "phone": request.form.get("phone", "").strip(),
            "address": request.form.get("address", "").strip(),
            "roll_no": request.form.get("roll_no", "").strip(),
            "class_name": request.form.get("class_name", "").strip(),
            "password": request.form.get("password", ""),
        }
        # Basic input validation
        if not all([data["name"], data["email"], data["password"]]):
            flash("Name, email and password are required.", "danger")
        elif len(data["password"]) < 6:
            flash("Password must be at least 6 characters.", "danger")
        elif "@" not in data["email"]:
            flash("Please enter a valid email address.", "danger")
        else:
            cur = get_db().cursor()
            try:
                cur.execute(
                    """INSERT INTO students
                       (name, email, phone, address, password, roll_no, class_name)
                       VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (data["name"], data["email"], data["phone"], data["address"],
                     generate_password_hash(data["password"]),
                     data["roll_no"], data["class_name"]),
                )
                get_db().commit()
                flash("Registration successful! Please log in.", "success")
                return redirect(url_for("student_login"))
            except Exception as e:
                get_db().rollback()
                if "Duplicate" in str(e) or "UNIQUE" in str(e).upper():
                    flash("An account with this email or roll number already exists.", "danger")
                else:
                    flash(f"Registration failed: {e}", "danger")
            finally:
                cur.close()
    return render_template("student_register.html")


@app.route("/student/login", methods=["GET", "POST"])
def student_login():
    if request.method == "POST":
        ensure_db()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        cur = get_db().cursor(dictionary=True)
        cur.execute("SELECT * FROM students WHERE email=%s", (email,))
        student = cur.fetchone()
        cur.close()
        if student and check_password_hash(student["password"], password):
            if student["status"] != "active":
                flash("Your account has been deactivated. Contact the library.", "danger")
                return render_template("student_login.html")
            session.clear()
            session["student_id"] = student["student_id"]
            session["student_name"] = student["name"]
            flash(f"Welcome, {student['name']}!", "success")
            return redirect(url_for("student_dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("student_login.html")


@app.route("/student/logout")
def student_logout():
    session.pop("student_id", None)
    session.pop("student_name", None)
    flash("You have been logged out.", "info")
    return redirect(url_for("student_login"))


# ----------------------------------------------------------------------
# Admin module
# ----------------------------------------------------------------------

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    db = get_db()
    cur = db.cursor(dictionary=True)

    stats = {}
    cur.execute("SELECT COUNT(*) c FROM books")
    stats["total_books"] = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) c FROM students")
    stats["total_students"] = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) c FROM issued_books WHERE status='issued'")
    stats["issued"] = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) c FROM returned_books")
    stats["returned"] = cur.fetchone()["c"]
    curdate_sql, _ = sql_frag()
    cur.execute(f"SELECT COUNT(*) c FROM issued_books WHERE status='issued' AND due_date < {curdate_sql}")
    stats["overdue"] = cur.fetchone()["c"]
    stats["pending"] = stats["issued"]          # awaiting return
    stats["available_copies"] = 0
    cur.execute("SELECT COALESCE(SUM(available),0) a FROM books")
    stats["available_copies"] = cur.fetchone()["a"]

    # Recent activity
    cur.execute("""
        SELECT r.return_id, b.title, s.name, r.return_date, r.late_fee
        FROM returned_books r
        JOIN books b ON r.book_id = b.book_id
        JOIN students s ON r.student_id = s.student_id
        ORDER BY r.returned_at DESC LIMIT 5
    """)
    recent_returns = cur.fetchall()

    cur.execute("""
        SELECT i.issue_id, b.title, s.name, i.issue_date, i.due_date
        FROM issued_books i
        JOIN books b ON i.book_id = b.book_id
        JOIN students s ON i.student_id = s.student_id
        WHERE i.status='issued'
        ORDER BY i.issued_at DESC LIMIT 5
    """)
    recent_issues = cur.fetchall()

    cur.close()
    return render_template("admin_dashboard.html", stats=stats,
                           recent_returns=recent_returns, recent_issues=recent_issues)


# ---------------- Students (admin) ----------------

@app.route("/admin/students")
@admin_required
def admin_students():
    q = request.args.get("q", "").strip()
    cur = get_db().cursor(dictionary=True)
    if q:
        cur.execute(
            """SELECT s.*, (SELECT COUNT(*) FROM issued_books i WHERE i.student_id=s.student_id AND i.status='issued') AS active_loans
               FROM students s
               WHERE s.name LIKE %s OR s.email LIKE %s OR s.roll_no LIKE %s
               ORDER BY s.student_id DESC""",
            (f"%{q}%",) * 3)
    else:
        cur.execute(
            """SELECT s.*, (SELECT COUNT(*) FROM issued_books i WHERE i.student_id=s.student_id AND i.status='issued') AS active_loans
               FROM students s ORDER BY s.student_id DESC""")
    students = cur.fetchall()
    cur.close()
    return render_template("admin_students.html", students=students, q=q)


@app.route("/admin/students/add", methods=["GET", "POST"])
@admin_required
def admin_student_add():
    if request.method == "POST":
        data = {k: request.form.get(k, "").strip() for k in
                ("name", "email", "phone", "address", "roll_no", "class_name")}
        password = request.form.get("password", "")
        if not all([data["name"], data["email"], password]):
            flash("Name, email and password are required.", "danger")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
        else:
            cur = get_db().cursor()
            try:
                cur.execute(
                    """INSERT INTO students (name,email,phone,address,password,roll_no,class_name)
                       VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (data["name"], data["email"].lower(), data["phone"], data["address"],
                     generate_password_hash(password), data["roll_no"], data["class_name"]))
                get_db().commit()
                flash("Student added successfully.", "success")
                return redirect(url_for("admin_students"))
            except Exception as e:
                get_db().rollback()
                flash("Duplicate email/roll number or database error.", "danger")
            finally:
                cur.close()
    return render_template("admin_student_form.html", student=None)


@app.route("/admin/students/<int:student_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_student_edit(student_id):
    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.execute("SELECT * FROM students WHERE student_id=%s", (student_id,))
    student = cur.fetchone()
    if not student:
        abort(404)
    if request.method == "POST":
        data = {k: request.form.get(k, "").strip() for k in
                ("name", "email", "phone", "address", "roll_no", "class_name")}
        status = request.form.get("status", "active")
        password = request.form.get("password", "").strip()
        try:
            if password:
                cur.execute(
                    """UPDATE students SET name=%s,email=%s,phone=%s,address=%s,
                       roll_no=%s,class_name=%s,status=%s,password=%s WHERE student_id=%s""",
                    (data["name"], data["email"].lower(), data["phone"], data["address"],
                     data["roll_no"], data["class_name"], status,
                     generate_password_hash(password), student_id))
            else:
                cur.execute(
                    """UPDATE students SET name=%s,email=%s,phone=%s,address=%s,
                       roll_no=%s,class_name=%s,status=%s WHERE student_id=%s""",
                    (data["name"], data["email"].lower(), data["phone"], data["address"],
                     data["roll_no"], data["class_name"], status, student_id))
            db.commit()
            flash("Student updated successfully.", "success")
            return redirect(url_for("admin_students"))
        except Exception:
            db.rollback()
            flash("Update failed (duplicate email/roll number?).", "danger")
    cur.close()
    return render_template("admin_student_form.html", student=student)


@app.route("/admin/students/<int:student_id>/delete", methods=["POST"])
@admin_required
def admin_student_delete(student_id):
    db = get_db()
    cur = db.cursor()
    # Prevent delete if student has active loans
    cur.execute("SELECT COUNT(*) FROM issued_books WHERE student_id=%s AND status='issued'", (student_id,))
    if cur.fetchone()[0] > 0:
        flash("Cannot delete: student has books still issued.", "danger")
    else:
        cur.execute("DELETE FROM students WHERE student_id=%s", (student_id,))
        db.commit()
        flash("Student deleted.", "success")
    cur.close()
    return redirect(url_for("admin_students"))


@app.route("/admin/students/<int:student_id>")
@admin_required
def admin_student_detail(student_id):
    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.execute("SELECT * FROM students WHERE student_id=%s", (student_id,))
    student = cur.fetchone()
    if not student:
        abort(404)
    cur.execute("""
        SELECT i.*, b.title, b.author FROM issued_books i
        JOIN books b ON i.book_id=b.book_id
        WHERE i.student_id=%s ORDER BY i.issued_at DESC""", (student_id,))
    issued = norm_rows(cur.fetchall())
    cur.execute("""
        SELECT r.*, b.title, b.author FROM returned_books r
        JOIN books b ON r.book_id=b.book_id
        WHERE r.student_id=%s ORDER BY r.returned_at DESC""", (student_id,))
    returned = norm_rows(cur.fetchall())
    cur.close()
    return render_template("admin_student_detail.html", student=student,
                           issued=issued, returned=returned,
                           today=date.today().isoformat())


# ---------------- Books ----------------

@app.route("/admin/books")
@admin_required
def admin_books():
    q = request.args.get("q", "").strip()
    cat = request.args.get("cat", "").strip()
    cur = get_db().cursor(dictionary=True)
    sql = """SELECT b.*, c.category_name FROM books b
             JOIN categories c ON b.category_id=c.category_id WHERE 1=1"""
    params = []
    if q:
        sql += " AND (b.title LIKE %s OR b.author LIKE %s OR b.isbn LIKE %s)"
        params += [f"%{q}%"] * 3
    if cat:
        sql += " AND c.category_name=%s"
        params.append(cat)
    sql += " ORDER BY b.book_id DESC"
    cur.execute(sql, params)
    books = cur.fetchall()
    cur.execute("SELECT * FROM categories ORDER BY category_name")
    categories = cur.fetchall()
    cur.close()
    return render_template("admin_books.html", books=books, categories=categories, q=q, cat=cat)


@app.route("/admin/books/add", methods=["GET", "POST"])
@admin_required
def admin_book_add():
    cur = get_db().cursor(dictionary=True)
    cur.execute("SELECT * FROM categories ORDER BY category_name")
    categories = cur.fetchall()
    if request.method == "POST":
        f = request.form
        try:
            total = int(f.get("total_copies", 1))
            available = int(f.get("available", total))
            cur.execute(
                """INSERT INTO books (title,author,isbn,category_id,publisher,total_copies,available,rack_no)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                (f["title"].strip(), f["author"].strip(), f.get("isbn", "").strip() or None,
                 int(f["category_id"]), f.get("publisher", "").strip(),
                 total, min(available, total), f.get("rack_no", "").strip()))
            get_db().commit()
            flash("Book added successfully.", "success")
            return redirect(url_for("admin_books"))
        except Exception as e:
            get_db().rollback()
            flash(f"Could not add book: {e}", "danger")
    cur.close()
    return render_template("admin_book_form.html", book=None, categories=categories)


@app.route("/admin/books/<int:book_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_book_edit(book_id):
    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.execute("""SELECT b.*, c.category_name FROM books b JOIN categories c ON b.category_id=c.category_id
                   WHERE b.book_id=%s""", (book_id,))
    book = cur.fetchone()
    if not book:
        abort(404)
    cur.execute("SELECT * FROM categories ORDER BY category_name")
    categories = cur.fetchall()
    if request.method == "POST":
        f = request.form
        try:
            total = int(f.get("total_copies", 1))
            cur.execute(
                """UPDATE books SET title=%s,author=%s,isbn=%s,category_id=%s,publisher=%s,
                   total_copies=%s,available=%s,rack_no=%s WHERE book_id=%s""",
                (f["title"].strip(), f["author"].strip(), f.get("isbn", "").strip() or None,
                 int(f["category_id"]), f.get("publisher", "").strip(), total,
                 int(f.get("available", total)), f.get("rack_no", "").strip(), book_id))
            db.commit()
            flash("Book updated.", "success")
            return redirect(url_for("admin_books"))
        except Exception as e:
            db.rollback()
            flash(f"Update failed: {e}", "danger")
    cur.close()
    return render_template("admin_book_form.html", book=book, categories=categories)


@app.route("/admin/books/<int:book_id>/delete", methods=["POST"])
@admin_required
def admin_book_delete(book_id):
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT COUNT(*) FROM issued_books WHERE book_id=%s AND status='issued'", (book_id,))
    if cur.fetchone()[0] > 0:
        flash("Cannot delete: book is currently issued.", "danger")
    else:
        cur.execute("DELETE FROM books WHERE book_id=%s", (book_id,))
        db.commit()
        flash("Book deleted.", "success")
    cur.close()
    return redirect(url_for("admin_books"))


# ---------------- Categories ----------------

@app.route("/admin/categories/add", methods=["POST"])
@admin_required
def admin_category_add():
    name = request.form.get("category_name", "").strip()
    if name:
        cur = get_db().cursor()
        try:
            cur.execute("INSERT INTO categories (category_name) VALUES (%s)", (name,))
            get_db().commit()
            flash("Category added.", "success")
        except Exception:
            get_db().rollback()
            flash("Category already exists.", "warning")
        finally:
            cur.close()
    return redirect(url_for("admin_books"))


@app.route("/admin/categories/<int:category_id>/delete", methods=["POST"])
@admin_required
def admin_category_delete(category_id):
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT COUNT(*) FROM books WHERE category_id=%s", (category_id,))
    if cur.fetchone()[0] > 0:
        flash("Cannot delete: category has books.", "danger")
    else:
        cur.execute("DELETE FROM categories WHERE category_id=%s", (category_id,))
        db.commit()
        flash("Category deleted.", "success")
    cur.close()
    return redirect(url_for("admin_books"))


# ---------------- Issue / Return ----------------

@app.route("/admin/issue", methods=["GET", "POST"])
@admin_required
def admin_issue():
    db = get_db()
    cur = db.cursor(dictionary=True)
    if request.method == "POST":
        book_id = int(request.form["book_id"])
        student_id = int(request.form["student_id"])
        issue_date = request.form.get("issue_date") or date.today().isoformat()
        due_date = request.form.get("due_date") or (date.today() + timedelta(days=LOAN_DAYS)).isoformat()
        try:
            # Check availability atomically
            cur.execute("UPDATE books SET available=available-1 WHERE book_id=%s AND available>0", (book_id,))
            if cur.rowcount == 0:
                db.rollback()
                flash("Book is not available (no copies left).", "danger")
            else:
                cur.execute(
                    """INSERT INTO issued_books (book_id,student_id,issue_date,due_date,issued_by)
                       VALUES (%s,%s,%s,%s,%s)""",
                    (book_id, student_id, issue_date, due_date, session["admin_id"]))
                db.commit()
                flash("Book issued successfully.", "success")
                return redirect(url_for("admin_issued"))
        except Exception as e:
            db.rollback()
            flash(f"Issue failed: {e}", "danger")
    # Form data: only available books + active students
    cur.execute("""SELECT b.*, c.category_name FROM books b JOIN categories c ON b.category_id=c.category_id
                   WHERE b.available>0 ORDER BY b.title""")
    books = cur.fetchall()
    cur.execute("SELECT * FROM students WHERE status='active' ORDER BY name")
    students = cur.fetchall()
    cur.close()
    return render_template("admin_issue.html", books=books, students=students,
                           today=date.today().isoformat(),
                           default_due=(date.today() + timedelta(days=LOAN_DAYS)).isoformat())


@app.route("/admin/return", methods=["GET", "POST"])
@admin_required
def admin_return():
    db = get_db()
    cur = db.cursor(dictionary=True)
    if request.method == "POST":
        issue_id = int(request.form["issue_id"])
        return_date = request.form.get("return_date") or date.today().isoformat()
        cur.execute("""SELECT i.*, b.title, s.name FROM issued_books i
                       JOIN books b ON i.book_id=b.book_id
                       JOIN students s ON i.student_id=s.student_id
                       WHERE i.issue_id=%s AND i.status='issued'""", (issue_id,))
        issue = cur.fetchone()
        if not issue:
            flash("Issued book record not found or already returned.", "danger")
        else:
            late_days, late_fee = compute_late_fee(issue["issue_date"], issue["due_date"], return_date)
            try:
                cur.execute("""INSERT INTO returned_books
                    (issue_id,book_id,student_id,issue_date,due_date,return_date,late_days,late_fee,returned_by)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (issue["issue_id"], issue["book_id"], issue["student_id"],
                     issue["issue_date"], issue["due_date"], return_date,
                     late_days, late_fee, session["admin_id"]))
                cur.execute("UPDATE issued_books SET status='returned' WHERE issue_id=%s", (issue_id,))
                cur.execute("UPDATE books SET available=available+1 WHERE book_id=%s", (issue["book_id"],))
                db.commit()
                msg = f"Book returned. Late fee: {late_fee}"
                flash(msg if late_fee else "Book returned on time.", "success" if not late_fee else "warning")
                return redirect(url_for("admin_returned"))
            except Exception as e:
                db.rollback()
                flash(f"Return failed: {e}", "danger")
    cur.execute("""SELECT i.issue_id, b.title, s.name, i.issue_date, i.due_date
                   FROM issued_books i JOIN books b ON i.book_id=b.book_id
                   JOIN students s ON i.student_id=s.student_id
                   WHERE i.status='issued' ORDER BY i.due_date""")
    issued = norm_rows(cur.fetchall())
    cur.close()
    return render_template("admin_return.html", issued=issued,
                           today=date.today().isoformat())


@app.route("/admin/returned/<int:return_id>/fine", methods=["POST"])
@admin_required
def admin_mark_fine_paid(return_id):
    cur = get_db().cursor()
    cur.execute("UPDATE returned_books SET fine_paid=1 WHERE return_id=%s", (return_id,))
    get_db().commit()
    cur.close()
    return redirect(request.referrer or url_for("admin_returned"))


@app.route("/admin/issued")
@admin_required
def admin_issued():
    cur = get_db().cursor(dictionary=True)
    cur.execute("""SELECT i.*, b.title, b.author, s.name AS student_name, s.roll_no,
                          """ + sql_frag()[1] + """ AS days_left
                   FROM issued_books i
                   JOIN books b ON i.book_id=b.book_id
                   JOIN students s ON i.student_id=s.student_id
                   WHERE i.status='issued'
                   ORDER BY i.due_date""")
    rows = cur.fetchall()
    cur.close()
    return render_template("admin_issued.html", rows=rows, today=date.today().isoformat())


@app.route("/admin/returned")
@admin_required
def admin_returned():
    cur = get_db().cursor(dictionary=True)
    cur.execute("""SELECT r.*, b.title, s.name AS student_name
                   FROM returned_books r
                   JOIN books b ON r.book_id=b.book_id
                   JOIN students s ON r.student_id=s.student_id
                   ORDER BY r.returned_at DESC""")
    rows = cur.fetchall()
    cur.close()
    return render_template("admin_returned.html", rows=rows)


# ---------------- Search ----------------

@app.route("/admin/search")
@admin_required
def admin_search():
    q = request.args.get("q", "").strip()
    results = {"books": [], "students": [], "issued": []}
    if q:
        db = get_db()
        cur = db.cursor(dictionary=True)
        like = f"%{q}%"
        cur.execute("""SELECT b.*, c.category_name FROM books b JOIN categories c ON b.category_id=c.category_id
                       WHERE b.title LIKE %s OR b.author LIKE %s OR b.isbn LIKE %s
                          OR c.category_name LIKE %s ORDER BY b.title""",
                    (like, like, like, like))
        results["books"] = cur.fetchall()
        cur.execute("""SELECT s.*, (SELECT COUNT(*) FROM issued_books i WHERE i.student_id=s.student_id AND i.status='issued') AS active_loans
                       FROM students s WHERE s.name LIKE %s OR s.email LIKE %s OR s.roll_no LIKE %s
                       ORDER BY s.name""", (like, like, like))
        results["students"] = cur.fetchall()
        cur.execute("""SELECT i.issue_id, b.title, s.name AS student_name, i.issue_date, i.due_date
                       FROM issued_books i JOIN books b ON i.book_id=b.book_id
                       JOIN students s ON i.student_id=s.student_id
                       WHERE i.status='issued' AND (b.title LIKE %s OR s.name LIKE %s)
                       ORDER BY i.due_date""", (like, like))
        results["issued"] = cur.fetchall()
        cur.close()
    return render_template("admin_search.html", q=q, results=results)


# ----------------------------------------------------------------------
# Student module
# ----------------------------------------------------------------------

@app.route("/student/dashboard")
@student_required
def student_dashboard():
    sid = session["student_id"]
    db = get_db()
    cur = db.cursor(dictionary=True)
    cur.execute("SELECT COUNT(*) c FROM issued_books WHERE student_id=%s AND status='issued'", (sid,))
    active = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) c FROM returned_books WHERE student_id=%s", (sid,))
    returned = cur.fetchone()["c"]
    cur.execute("SELECT COALESCE(SUM(late_fee),0) f FROM returned_books WHERE student_id=%s AND fine_paid=0", (sid,))
    unpaid = cur.fetchone()["f"]
    cur.execute("""SELECT i.*, b.title, b.author, c.category_name FROM issued_books i
                   JOIN books b ON i.book_id=b.book_id JOIN categories c ON b.category_id=c.category_id
                   WHERE i.student_id=%s AND i.status='issued' ORDER BY i.due_date""", (sid,))
    current = norm_rows(cur.fetchall())
    cur.close()
    return render_template("student_dashboard.html", active=active, returned=returned,
                           unpaid=unpaid, current=current,
                           today=date.today().isoformat())


@app.route("/student/books")
@student_required
def student_books():
    q = request.args.get("q", "").strip()
    cur = get_db().cursor(dictionary=True)
    sql = """SELECT b.*, c.category_name FROM books b JOIN categories c ON b.category_id=c.category_id WHERE b.available>0"""
    params = []
    if q:
        sql += " AND (b.title LIKE %s OR b.author LIKE %s OR b.isbn LIKE %s OR c.category_name LIKE %s)"
        params = [f"%{q}%"] * 4
    sql += " ORDER BY b.title"
    cur.execute(sql, params)
    books = cur.fetchall()
    cur.close()
    return render_template("student_books.html", books=books, q=q)


@app.route("/student/issue/<int:book_id>", methods=["POST"])
@student_required
def student_issue(book_id):
    db = get_db()
    cur = db.cursor(dictionary=True)
    sid = session["student_id"]
    cur.execute("""SELECT i.issue_id FROM issued_books i
                   JOIN books b ON i.book_id=b.book_id
                   WHERE i.student_id=%s AND i.book_id=%s AND i.status='issued'""", (sid, book_id))
    if cur.fetchone():
        flash("You already have this book issued.", "warning")
        return redirect(url_for("student_books"))
    cur.execute("UPDATE books SET available=available-1 WHERE book_id=%s AND available>0", (book_id,))
    if cur.rowcount == 0:
        db.rollback()
        flash("This book is not available right now.", "danger")
        return redirect(url_for("student_books"))
    issue_date = date.today()
    due = issue_date + timedelta(days=LOAN_DAYS)
    cur.execute(
        "INSERT INTO issued_books (book_id,student_id,issue_date,due_date) VALUES (%s,%s,%s,%s)",
        (book_id, sid, issue_date.isoformat(), due.isoformat()))
    db.commit()
    cur.close()
    flash("Book issued to you successfully!", "success")
    return redirect(url_for("student_dashboard"))


@app.route("/student/return/<int:issue_id>", methods=["POST"])
@student_required
def student_return(issue_id):
    db = get_db()
    cur = db.cursor(dictionary=True)
    sid = session["student_id"]
    cur.execute("""SELECT i.*, b.title FROM issued_books i JOIN books b ON i.book_id=b.book_id
                   WHERE i.issue_id=%s AND i.student_id=%s AND i.status='issued'""",
                (issue_id, sid))
    issue = cur.fetchone()
    if not issue:
        flash("Record not found.", "danger")
        return redirect(url_for("student_dashboard"))
    return_date = date.today().isoformat()
    late_days, late_fee = compute_late_fee(issue["issue_date"], issue["due_date"], return_date)
    cur.execute("""INSERT INTO returned_books
        (issue_id,book_id,student_id,issue_date,due_date,return_date,late_days,late_fee)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
        (issue["issue_id"], issue["book_id"], sid, issue["issue_date"],
         issue["due_date"], return_date, late_days, late_fee))
    cur.execute("UPDATE issued_books SET status='returned' WHERE issue_id=%s", (issue_id,))
    cur.execute("UPDATE books SET available=available+1 WHERE book_id=%s", (issue["book_id"],))
    db.commit()
    cur.close()
    flash(f"{issue['title']} returned. Late fee: {late_fee}", "success" if not late_fee else "warning")
    return redirect(url_for("student_dashboard"))


@app.route("/student/profile", methods=["GET", "POST"])
@student_required
def student_profile():
    db = get_db()
    cur = db.cursor(dictionary=True)
    sid = session["student_id"]
    if request.method == "POST":
        f = request.form
        cur.execute("SELECT password FROM students WHERE student_id=%s", (sid,))
        current = cur.fetchone()["password"]
        if f.get("current_password") and not check_password_hash(current, f["current_password"]):
            flash("Current password is incorrect.", "danger")
        else:
            new_pw = f.get("new_password", "").strip()
            if new_pw and len(new_pw) < 6:
                flash("New password must be at least 6 characters.", "danger")
            else:
                cur.execute(
                    """UPDATE students SET name=%s,phone=%s,address=%s,class_name=%s,
                       password=COALESCE(%s,password) WHERE student_id=%s""",
                    (f["name"].strip(), f.get("phone", "").strip(), f.get("address", "").strip(),
                     f.get("class_name", "").strip(),
                     generate_password_hash(new_pw) if new_pw else None, sid))
                db.commit()
                session["student_name"] = f["name"].strip()
                flash("Profile updated.", "success")
                return redirect(url_for("student_profile"))
    cur.execute("SELECT * FROM students WHERE student_id=%s", (sid,))
    student = cur.fetchone()
    cur.close()
    return render_template("student_profile.html", student=student)


@app.route("/student/history")
@student_required
def student_history():
    cur = get_db().cursor(dictionary=True)
    cur.execute("""SELECT r.*, b.title, b.author FROM returned_books r
                   JOIN books b ON r.book_id=b.book_id
                   WHERE r.student_id=%s ORDER BY r.returned_at DESC""",
                (session["student_id"],))
    returned = cur.fetchall()
    cur.close()
    return render_template("student_history.html", returned=returned)


@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(debug=True, port=5000)
