# Library Management System (LMS)

A complete, responsive Library Management System built with **Flask + MySQL**
(frontend: HTML5, CSS3, JavaScript, Bootstrap 5). Suitable for a B.Tech CS
college project.

## Features

### Admin Module
- Admin login/logout with session management
- Dashboard: total books, students, issued, returned, pending, overdue,
  available copies, recent activity
- Student CRUD (add / edit / delete / view details / search / activate-deactivate)
- Book CRUD, search by title/author/ISBN, category filter, availability status
- Category management
- Issue book to student (with availability check) and return book
- Automatic late-fee calculation ($2/day after a 14-day loan)
- Issued / returned book registers, fine payment tracking
- Global search across books, students, and issued records

### Student Module
- Self-registration and login
- Profile view/update + password change
- Browse available books and issue books to self
- Return books (late fee auto-calculated)
- View current loans and full borrowing history

### Security
- Passwords hashed with Werkzeug `scrypt`
- Parameterized SQL queries (SQL-injection safe)
- Session-based auth, role access control (admin vs student decorators)
- Input validation on registration/forms

## Project Structure

```
Library project/
├── app.py               # Flask application: all routes & business logic
├── database.py          # DB layer: MySQL primary + automatic SQLite fallback
├── schema.sql           # MySQL schema + sample data
├── schema_sqlite.sql    # SQLite schema + sample data (fallback)
├── library.db           # SQLite database (created automatically on fallback)
├── run.bat              # One-click launcher for Windows
├── .env.example         # Copy to .env and set DB credentials
├── requirements.txt     # Python dependencies
├── README.md
├── templates/           # Jinja2 HTML templates (Bootstrap 5 UI)
│   ├── base_admin.html      # Admin layout (sidebar + topbar)
│   ├── base_student.html    # Student layout (navbar)
│   ├── admin_*.html         # Admin pages (dashboard, students, books, issue, return, search...)
│   ├── student_*.html       # Student pages (dashboard, books, profile, history)
│   ├── *_login.html, student_register.html
│   └── 404.html
└── static/
    ├── css/style.css    # Custom styles (sidebar, stat cards, auth pages)
    └── js/main.js       # Shared JS (alert auto-dismiss)
```

## Setup & Run (VS Code / Windows)

### 1. Install MySQL
You already have MySQL 8.0 installed. Make sure the service is running:

```powershell
# check service
Get-Service | Where-Object {$_.Name -like "*mysql*"}
```

### 2. Create a virtual environment & install dependencies

```powershell
cd "C:\Users\Arbajkhan\Library project"
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Configure database credentials

Create a `.env` file in the project folder (copy `.env.example`):

```env
DB_BACKEND=auto
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=library_management_system
DB_PORT=3306
SECRET_KEY=change-this-to-a-random-string
```

**SQLite fallback:** if MySQL is unreachable (wrong/missing password,
service not running), the app automatically falls back to a local
`library.db` SQLite file so it always runs. Set `DB_BACKEND=mysql` to
force MySQL (it will raise an error instead of falling back), or
`DB_BACKEND=sqlite` to force SQLite.

### 4. Run the app

Easiest — double-click **`run.bat`**, or:

```powershell
cd "C:\Users\Arbajkhan\Library project"
.\venv\Scripts\python.exe app.py
```

On first run, `database.py` automatically creates the database,
all tables, and sample data (equivalent to running `schema.sql`).

Open **http://127.0.0.1:5000** in your browser.

### Demo accounts

| Role    | Email                | Password    |
|---------|----------------------|-------------|
| Admin   | admin@example.com    | admin123    |
| Student | rahul@example.com    | student123  |
| Student | priya@example.com    | student123  |
| Student | amit@example.com     | student123  |

## How it works

- `database.py → get_db()` returns a per-request MySQL connection via
  `flask.g`; `init_database()` runs `schema.sql` once.
- `app.py` exposes all routes. `@admin_required` / `@student_required`
  decorators enforce access control using `flask.session`.
- Issuing a book decrements `books.available` atomically
  (`UPDATE ... WHERE available>0`) to prevent over-issue.
- Returning a book inserts into `returned_books` with computed
  `late_days`/`late_fee`, marks the `issued_books` row returned, and
  increments availability — all in one transaction.

## Manual database setup (optional)

If you prefer running the SQL yourself:

```powershell
mysql -u root -p < schema.sql
```

## Notes

- Late fee rate and loan period are constants at the top of `app.py`
  (`LOAN_DAYS = 14`, `FINE_PER_DAY = 2.0`).
- Bootstrap 5, Bootstrap Icons are loaded from CDN — an internet
  connection is needed for the UI.
