-- 图书管理系统数据库创建脚本
-- 数据库：PostgreSQL
--
-- 使用方法：
-- 1. 先使用 postgres 等超级用户连接 PostgreSQL。
-- 2. 如果还没有数据库，先执行：
--      CREATE DATABASE library_system;
-- 3. 切换到 library_system 数据库后，执行本脚本。
--
-- psql 示例：
--      psql -U postgres -d library_system -f create_database.sql

CREATE TABLE IF NOT EXISTS SystemUser (
    user_id INT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password VARCHAR(100) NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('管理员', '普通用户'))
);

CREATE TABLE IF NOT EXISTS Book (
    book_id INT PRIMARY KEY,
    book_name VARCHAR(100) NOT NULL,
    author VARCHAR(50) NOT NULL,
    publisher VARCHAR(100),
    price DECIMAL(8, 2) CHECK (price >= 0),
    stock INT CHECK (stock >= 0)
);

CREATE TABLE IF NOT EXISTS Reader (
    reader_id INT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    reader_name VARCHAR(50) NOT NULL,
    gender VARCHAR(10),
    phone VARCHAR(20),
    FOREIGN KEY (user_id) REFERENCES SystemUser(user_id)
);

CREATE TABLE IF NOT EXISTS Admin (
    admin_id INT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    admin_name VARCHAR(50) NOT NULL,
    FOREIGN KEY (user_id) REFERENCES SystemUser(user_id)
);

CREATE TABLE IF NOT EXISTS Borrow (
    borrow_id INT PRIMARY KEY,
    book_id INT NOT NULL,
    reader_id INT NOT NULL,
    borrow_date DATE NOT NULL,
    return_date DATE,
    borrow_status VARCHAR(20) NOT NULL CHECK (borrow_status IN ('未归还', '已归还')),
    FOREIGN KEY (book_id) REFERENCES Book(book_id),
    FOREIGN KEY (reader_id) REFERENCES Reader(reader_id)
);

-- 索引设计
CREATE INDEX IF NOT EXISTS idx_user_role ON SystemUser(role);
CREATE INDEX IF NOT EXISTS idx_book_name ON Book(book_name);
CREATE INDEX IF NOT EXISTS idx_reader_user_id ON Reader(user_id);
CREATE INDEX IF NOT EXISTS idx_reader_name ON Reader(reader_name);
CREATE INDEX IF NOT EXISTS idx_admin_user_id ON Admin(user_id);
CREATE INDEX IF NOT EXISTS idx_borrow_book_id ON Borrow(book_id);
CREATE INDEX IF NOT EXISTS idx_borrow_reader_id ON Borrow(reader_id);
CREATE INDEX IF NOT EXISTS idx_borrow_status ON Borrow(borrow_status);

-- 测试数据
INSERT INTO SystemUser (user_id, username, password, role) VALUES
    (1, 'admin', '123456', '管理员'),
    (2, 'reader01', '123456', '普通用户'),
    (3, 'reader02', '123456', '普通用户'),
    (4, 'reader03', '123456', '普通用户')
ON CONFLICT (user_id) DO NOTHING;

INSERT INTO Book (book_id, book_name, author, publisher, price, stock) VALUES
    (1, '数据库系统概论', '王珊', '高等教育出版社', 59.00, 5),
    (2, 'Python程序设计', '董付国', '清华大学出版社', 68.00, 4),
    (3, '数据结构', '严蔚敏', '清华大学出版社', 45.00, 3),
    (4, '计算机网络', '谢希仁', '电子工业出版社', 55.00, 6)
ON CONFLICT (book_id) DO NOTHING;

INSERT INTO Admin (admin_id, user_id, admin_name) VALUES
    (1, 1, '系统管理员')
ON CONFLICT (admin_id) DO NOTHING;

INSERT INTO Reader (reader_id, user_id, reader_name, gender, phone) VALUES
    (1, 2, '杨洁', '女', '13800000001'),
    (2, 3, '张三', '男', '13800000002'),
    (3, 4, '李四', '男', '13800000003')
ON CONFLICT (reader_id) DO NOTHING;

INSERT INTO Borrow (borrow_id, book_id, reader_id, borrow_date, return_date, borrow_status) VALUES
    (1, 1, 1, '2026-05-01', NULL, '未归还'),
    (2, 2, 2, '2026-05-03', '2026-05-15', '已归还'),
    (3, 3, 3, '2026-05-06', NULL, '未归还')
ON CONFLICT (borrow_id) DO NOTHING;

-- 数据库用户与授权
-- 如果用户已存在，DO 块会跳过创建。
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'library_admin') THEN
        CREATE USER library_admin WITH PASSWORD '123456';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'library_user') THEN
        CREATE USER library_user WITH PASSWORD '123456';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE library_system TO library_admin;
GRANT CONNECT ON DATABASE library_system TO library_user;
GRANT USAGE ON SCHEMA public TO library_admin;
GRANT USAGE ON SCHEMA public TO library_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON SystemUser, Book, Reader, Admin, Borrow TO library_admin;
GRANT SELECT ON Book, Reader, Borrow TO library_user;
