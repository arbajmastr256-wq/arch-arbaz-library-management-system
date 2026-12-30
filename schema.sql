-- =====================================================================
-- Library Management System - MySQL Schema + Sample Data
-- Database: library_management_system
-- =====================================================================

CREATE DATABASE IF NOT EXISTS library_management_system
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE library_management_system;

-- ---------------------------------------------------------------------
-- 1. admin : administrators who manage the system
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS admin (
    admin_id    INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    email       VARCHAR(150) NOT NULL UNIQUE,
    password    VARCHAR(255) NOT NULL,          -- hashed with werkzeug
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ---------------------------------------------------------------------
-- 2. categories : book categories
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS categories (
    category_id   INT AUTO_INCREMENT PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL UNIQUE
);

-- ---------------------------------------------------------------------
-- 3. students : student records + login credentials
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS students (
    student_id    INT AUTO_INCREMENT PRIMARY KEY,
    name          VARCHAR(100) NOT NULL,
    email         VARCHAR(150) NOT NULL UNIQUE,
    phone         VARCHAR(20),
    address       VARCHAR(255),
    password      VARCHAR(255) NOT NULL,        -- hashed with werkzeug
    roll_no       VARCHAR(50) UNIQUE,
    class_name    VARCHAR(50),
    status        ENUM('active','inactive') DEFAULT 'active',
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ---------------------------------------------------------------------
-- 4. books : book catalog
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS books (
    book_id      INT AUTO_INCREMENT PRIMARY KEY,
    title        VARCHAR(200) NOT NULL,
    author       VARCHAR(150) NOT NULL,
    isbn         VARCHAR(20) UNIQUE,
    category_id  INT NOT NULL,
    publisher    VARCHAR(150),
    total_copies INT NOT NULL DEFAULT 1,
    available    INT NOT NULL DEFAULT 1,        -- maintained on issue/return
    rack_no      VARCHAR(20),
    added_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_books_category
        FOREIGN KEY (category_id) REFERENCES categories(category_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

-- ---------------------------------------------------------------------
-- 5. issued_books : currently issued / pending-return records
--    A row is moved to returned_books when the book comes back.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS issued_books (
    issue_id      INT AUTO_INCREMENT PRIMARY KEY,
    book_id       INT NOT NULL,
    student_id    INT NOT NULL,
    issue_date    DATE NOT NULL,
    due_date      DATE NOT NULL,
    status        ENUM('issued','returned') DEFAULT 'issued',
    issued_by     INT,                          -- admin who issued it (NULL = self)
    issued_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_issue_book    FOREIGN KEY (book_id)    REFERENCES books(book_id)    ON DELETE CASCADE,
    CONSTRAINT fk_issue_student FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    CONSTRAINT fk_issue_admin   FOREIGN KEY (issued_by)  REFERENCES admin(admin_id)   ON DELETE SET NULL
);

-- ---------------------------------------------------------------------
-- 6. returned_books : history of returned books incl. late fee
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS returned_books (
    return_id     INT AUTO_INCREMENT PRIMARY KEY,
    issue_id      INT NOT NULL UNIQUE,          -- links back to issued_books row
    book_id       INT NOT NULL,
    student_id    INT NOT NULL,
    issue_date    DATE NOT NULL,
    due_date      DATE NOT NULL,
    return_date   DATE NOT NULL,
    late_days     INT NOT NULL DEFAULT 0,
    late_fee      DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    fine_paid     TINYINT(1) NOT NULL DEFAULT 0,
    returned_by   INT,                          -- admin who processed return (NULL = self)
    returned_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_ret_issue   FOREIGN KEY (issue_id)   REFERENCES issued_books(issue_id) ON DELETE CASCADE,
    CONSTRAINT fk_ret_book    FOREIGN KEY (book_id)    REFERENCES books(book_id)         ON DELETE CASCADE,
    CONSTRAINT fk_ret_student FOREIGN KEY (student_id) REFERENCES students(student_id)   ON DELETE CASCADE,
    CONSTRAINT fk_ret_admin   FOREIGN KEY (returned_by) REFERENCES admin(admin_id)       ON DELETE SET NULL
);

-- ---------------------------------------------------------------------
-- Sample data
-- Passwords (all hashed with werkzeug scrypt):
--   admin   : admin@example.com  / admin123
--   student : rahul@example.com  / student123
-- ---------------------------------------------------------------------

INSERT IGNORE INTO admin (name, email, password) VALUES
('Super Admin', 'admin@example.com',
 'scrypt:32768:8:1$7k4uxhheixBQsoZI$f41262b220dd6d4bd081abc017aa64e2ce96de8b60a5bab1096d2d73fda224f0848fe02771acbb4929cea9b091f6687b18a260d8cdebc34fb27eef511554b7a2');

INSERT IGNORE INTO categories (category_name) VALUES
('Fiction'), ('Programming'), ('Science'), ('History'),
('Mathematics'), ('Biography'), ('Reference');

INSERT IGNORE INTO students (name, email, phone, address, password, roll_no, class_name) VALUES
('Rahul Sharma',  'rahul@example.com',  '9876543210', 'Hostel Block A, Room 12',
 'scrypt:32768:8:1$qm4tv0ZhjIACe4I6$85de0c8cc209746712bd9e3d466eef4d9a285b0e2c06096c47018242e93041ebc80f0d569fe462d0a3d3b4b3db6e26a18a3101e36d013e8ac3357c3050d11a2f',
 'CS101', 'B.Tech CSE - 1st Year'),
('Priya Verma',   'priya@example.com',  '9876543211', 'MG Road, Delhi',
 'scrypt:32768:8:1$qm4tv0ZhjIACe4I6$85de0c8cc209746712bd9e3d466eef4d9a285b0e2c06096c47018242e93041ebc80f0d569fe462d0a3d3b4b3db6e26a18a3101e36d013e8ac3357c3050d11a2f',
 'CS102', 'B.Tech CSE - 1st Year'),
('Amit Kumar',    'amit@example.com',   '9876543212', 'Sector 21, Noida',
 'scrypt:32768:8:1$qm4tv0ZhjIACe4I6$85de0c8cc209746712bd9e3d466eef4d9a285b0e2c06096c47018242e93041ebc80f0d569fe462d0a3d3b4b3db6e26a18a3101e36d013e8ac3357c3050d11a2f',
 'EC101', 'B.Tech ECE - 2nd Year');

INSERT IGNORE INTO books (title, author, isbn, category_id, publisher, total_copies, available, rack_no) VALUES
('Clean Code',            'Robert C. Martin',       '9780132350884', 2, 'Prentice Hall', 5, 4, 'A1'),
('Introduction to Algorithms','Cormen et al.',       '9780262033848', 5, 'MIT Press',     3, 3, 'A2'),
('The Alchemist',         'Paulo Coelho',           '9780061122415', 1, 'HarperOne',     6, 5, 'B1'),
('A Brief History of Time','Stephen Hawking',       '9780553380163', 3, 'Bantam',        4, 4, 'B2'),
('Database System Concepts','Silberschatz et al.',  '9780078022159', 2, 'McGraw-Hill',   5, 3, 'A3'),
('Sapiens',               'Yuval Noah Harari',     '9780062316097', 4, 'Harper',        4, 4, 'C1'),
('To Kill a Mockingbird', 'Harper Lee',             '9780060935467', 1, 'HarperCollins', 5, 5, 'B3'),
('The Pragmatic Programmer','Hunt & Thomas',        '9780135957059', 2, 'Addison-Wesley',4, 2, 'A4');
