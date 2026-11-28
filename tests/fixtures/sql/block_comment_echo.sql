/* Fixture regression: câu lệnh hợp lệ vẫn được chạy khi file bắt đầu bằng block comment. */
SELECT %(message)s::text AS message;
