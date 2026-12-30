-- =====================================================================
-- Library Management System - SQLite Schema + Sample Data (fallback)
-- Used automatically when MySQL is unreachable.
-- =====================================================================

CREATE TABLE IF NOT EXISTS admin (
    admin_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE,
    password    TEXT NOT NULL,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS categories (
    category_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    category_name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS students (
    student_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    phone         TEXT,
    address       TEXT,
    password      TEXT NOT NULL,
    roll_no       TEXT UNIQUE,
    class_name    TEXT,
    status        TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','inactive')),
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS books (
    book_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT NOT NULL,
    author       TEXT NOT NULL,
    isbn         TEXT UNIQUE,
    category_id  INTEGER NOT NULL,
    publisher    TEXT,
    total_copies INTEGER NOT NULL DEFAULT 1,
    available    INTEGER NOT NULL DEFAULT 1,
    rack_no      TEXT,
    added_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (category_id) REFERENCES categories(category_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS issued_books (
    issue_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id       INTEGER NOT NULL,
    student_id    INTEGER NOT NULL,
    issue_date    TEXT NOT NULL,
    due_date      TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'issued' CHECK (status IN ('issued','returned')),
    issued_by     INTEGER,
    issued_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (book_id)    REFERENCES books(book_id)     ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (issued_by)  REFERENCES admin(admin_id)    ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS returned_books (
    return_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    issue_id      INTEGER NOT NULL UNIQUE,
    book_id       INTEGER NOT NULL,
    student_id    INTEGER NOT NULL,
    issue_date    TEXT NOT NULL,
    due_date      TEXT NOT NULL,
    return_date   TEXT NOT NULL,
    late_days     INTEGER NOT NULL DEFAULT 0,
    late_fee      REAL NOT NULL DEFAULT 0.0,
    fine_paid     INTEGER NOT NULL DEFAULT 0,
    returned_by   INTEGER,
    returned_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (issue_id)    REFERENCES issued_books(issue_id) ON DELETE CASCADE,
    FOREIGN KEY (book_id)     REFERENCES books(book_id)         ON DELETE CASCADE,
    FOREIGN KEY (student_id)  REFERENCES students(student_id)   ON DELETE CASCADE,
    FOREIGN KEY (returned_by) REFERENCES admin(admin_id)        ON DELETE SET NULL
);

-- Sample data (same accounts as schema.sql)
INSERT OR IGNORE INTO admin (name, email, password) VALUES
('Super Admin', 'admin@example.com',
 'scrypt:32768:8:1$7k4uxhheixBQsoZI$f41262b220dd6d4bd081abc017aa64e2ce96de8b60a5bab1096d2d73fda224f0848fe02771acbb4929cea9b091f6687b18a260d8cdebc34fb27eef511554b7a2');

INSERT OR IGNORE INTO categories (category_name) VALUES
('Fiction'), ('Programming'), ('Science'), ('History'),
('Mathematics'), ('Biography'), ('Reference');

INSERT OR IGNORE INTO students (name, email, phone, address, password, roll_no, class_name) VALUES
('Rahul Sharma',  'rahul@example.com',  '9876543210', 'Hostel Block A, Room 12',
 'scrypt:32768:8:1$qm4tv0ZhjIACe4I6$85de0c8cc209746712bd9e3d466eef4d9a285b0e2c06096c47018242e93041ebc80f0d569fe462d0a3d3b4b3db6e26a18a3101e36d013e8ac3357c3050d11a2f',
 'CS101', 'B.Tech CSE - 1st Year'),
('Priya Verma',   'priya@example.com',  '9876543211', 'MG Road, Delhi',
 'scrypt:32768:8:1$qm4tv0ZhjIACe4I6$85de0c8cc209746712bd9e3d466eef4d9a285b0e2c06096c47018242e93041ebc80f0d569fe462d0a3d3b4b3db6e26a18a3101e36d013e8ac3357c3050d11a2f',
 'CS102', 'B.Tech CSE - 1st Year'),
('Amit Kumar',    'amit@example.com',   '9876543212', 'Sector 21, Noida',
 'scrypt:32768:8:1$qm4tv0ZhjIACe4I6$85de0c8cc209746712bd9e3d466eef4d9a285b0e2c06096c47018242e93041ebc80f0d569fe462d0a3d3b4b3db6e26a18a3101e36d013e8ac3357c3050d11a2f',
 'EC101', 'B.Tech ECE - 2nd Year');

INSERT OR IGNORE INTO books (title, author, isbn, category_id, publisher, total_copies, available, rack_no) VALUES
('Clean Code',            'Robert C. Martin',       '9780132350884', 2, 'Prentice Hall', 5, 4, 'A1'),
('Introduction to Algorithms','Cormen et al.',       '9780262033848', 5, 'MIT Press',     3, 3, 'A2'),
('The Alchemist',         'Paulo Coelho',           '9780061122415', 1, 'HarperOne',     6, 5, 'B1'),
('A Brief History of Time','Stephen Hawking',       '9780553380163', 3, 'Bantam',        4, 4, 'B2'),
('Database System Concepts','Silberschatz et al.',  '9780078022159', 2, 'McGraw-Hill',   5, 3, 'A3'),
('Sapiens',               'Yuval Noah Harari',     '9780062316097', 4, 'Harper',        4, 4, 'C1'),
('To Kill a Mockingbird', 'Harper Lee',             '9780060935467', 1, 'HarperCollins', 5, 5, 'B3'),
('The Pragmatic Programmer','Hunt & Thomas',        '9780135957059', 2, 'Addison-Wesley',4, 2, 'A4');
