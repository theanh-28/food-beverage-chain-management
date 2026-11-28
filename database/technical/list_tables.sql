-- Metadata nền tảng: chỉ trả các base table do ứng dụng sở hữu trong schema public.
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
ORDER BY table_name;
