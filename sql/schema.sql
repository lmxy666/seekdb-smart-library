CREATE TABLE IF NOT EXISTS users (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    username VARCHAR(32) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    display_name VARCHAR(80) NOT NULL,
    role VARCHAR(10) NOT NULL,
    enabled TINYINT NOT NULL DEFAULT 1,
    loan_limit INT NOT NULL DEFAULT 5,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_user_role CHECK (role IN ('admin', 'reader')),
    CONSTRAINT ck_user_enabled CHECK (enabled IN (0, 1)),
    CONSTRAINT ck_user_limit CHECK (loan_limit BETWEEN 0 AND 20)
);

CREATE TABLE IF NOT EXISTS categories (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(60) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS authors (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS books (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    code VARCHAR(24) NOT NULL UNIQUE,
    title VARCHAR(160) NOT NULL,
    category_id BIGINT NOT NULL,
    summary VARCHAR(1600) NOT NULL,
    topics VARCHAR(180) NOT NULL DEFAULT '',
    total_copies INT NOT NULL,
    available_copies INT NOT NULL,
    is_public TINYINT NOT NULL DEFAULT 1,
    embedding VECTOR(512) NULL,
    archived_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_books_category_visibility (category_id, is_public, archived_at),
    CONSTRAINT fk_books_category FOREIGN KEY (category_id) REFERENCES categories(id),
    CONSTRAINT ck_books_copies CHECK (total_copies >= available_copies AND available_copies >= 0),
    CONSTRAINT ck_books_public CHECK (is_public IN (0, 1))
);

CREATE TABLE IF NOT EXISTS book_authors (
    book_id BIGINT NOT NULL,
    author_id BIGINT NOT NULL,
    author_order INT NOT NULL,
    PRIMARY KEY (book_id, author_id),
    INDEX idx_book_authors_author (author_id, book_id),
    CONSTRAINT fk_book_authors_book FOREIGN KEY (book_id) REFERENCES books(id),
    CONSTRAINT fk_book_authors_author FOREIGN KEY (author_id) REFERENCES authors(id),
    CONSTRAINT ck_book_authors_order CHECK (author_order >= 1)
);

CREATE TABLE IF NOT EXISTS loans (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    book_id BIGINT NOT NULL,
    reader_id BIGINT NOT NULL,
    opened_by BIGINT NOT NULL,
    closed_by BIGINT NULL,
    borrowed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    due_at DATETIME NOT NULL,
    closed_at DATETIME NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'active',
    renewal_count INT NOT NULL DEFAULT 0,
    INDEX idx_loans_reader_status (reader_id, status, book_id),
    INDEX idx_loans_book_status (book_id, status),
    INDEX idx_loans_status_due (status, due_at),
    CONSTRAINT fk_loans_book FOREIGN KEY (book_id) REFERENCES books(id),
    CONSTRAINT fk_loans_reader FOREIGN KEY (reader_id) REFERENCES users(id),
    CONSTRAINT fk_loans_opened_by FOREIGN KEY (opened_by) REFERENCES users(id),
    CONSTRAINT fk_loans_closed_by FOREIGN KEY (closed_by) REFERENCES users(id),
    CONSTRAINT ck_loans_status CHECK (status IN ('active', 'returned', 'lost', 'damaged')),
    CONSTRAINT ck_loans_renewals CHECK (renewal_count BETWEEN 0 AND 2),
    CONSTRAINT ck_loans_dates CHECK (due_at >= borrowed_at AND (closed_at IS NULL OR closed_at >= borrowed_at)),
    CONSTRAINT ck_loans_close CHECK (
        (status = 'active' AND closed_at IS NULL AND closed_by IS NULL)
        OR (status <> 'active' AND closed_at IS NOT NULL AND closed_by IS NOT NULL)
    )
);
