USE smart_library;

-- 按书名、作者和类别查询图书及馆藏
SELECT b.code, b.title, c.name AS category, a.name AS author,
       b.total_copies, b.available_copies
FROM books b
JOIN categories c ON c.id = b.category_id
JOIN book_authors ba ON ba.book_id = b.id
JOIN authors a ON a.id = ba.author_id
WHERE b.archived_at IS NULL AND b.is_public = 1
  AND (b.title LIKE '%三体%' OR a.name = '刘慈欣')
ORDER BY b.code, ba.author_order;

-- 读者本人借阅记录。应用绑定当前会话用户编号
SELECT l.id, b.title, u.display_name, l.borrowed_at, l.due_at, l.status
FROM loans l
JOIN books b ON b.id = l.book_id
JOIN users u ON u.id = l.reader_id
WHERE u.username = 'reader'
ORDER BY l.borrowed_at DESC, l.id DESC;

-- 热门图书
SELECT b.code, b.title, COUNT(l.id) AS loan_count
FROM books b
JOIN loans l ON l.book_id = b.id
GROUP BY b.id, b.code, b.title
ORDER BY loan_count DESC, b.code
LIMIT 6;

-- 逾期借阅
SELECT l.id, b.title, u.display_name, l.due_at
FROM loans l
JOIN books b ON b.id = l.book_id
JOIN users u ON u.id = l.reader_id
WHERE l.status = 'active' AND l.due_at < CURRENT_TIMESTAMP
ORDER BY l.due_at;

-- 库存与在借记录核对。正常应返回零行
SELECT b.code, b.total_copies, b.available_copies, COUNT(l.id) AS active_loans
FROM books b
LEFT JOIN loans l ON b.id = l.book_id AND l.status = 'active'
GROUP BY b.id, b.code, b.total_copies, b.available_copies
HAVING b.total_copies - b.available_copies <> COUNT(l.id);

-- 语义 SQL 演示。用《我，机器人》的向量检索其它书
SELECT b.code, b.title, c.name AS category, b.available_copies,
       l2_distance(b.embedding, probe.embedding) AS distance
FROM books b
JOIN categories c ON c.id = b.category_id
JOIN books probe ON probe.code = 'BK-1002'
WHERE b.is_public = 1 AND b.archived_at IS NULL AND b.embedding IS NOT NULL
  AND b.id <> probe.id
ORDER BY distance, b.id
LIMIT 8;
