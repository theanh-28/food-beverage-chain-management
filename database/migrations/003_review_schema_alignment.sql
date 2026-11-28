-- Báo cáo không xác định EmailNV là khóa ứng viên; bỏ ràng buộc vật lý thừa.
ALTER TABLE nhan_vien DROP CONSTRAINT IF EXISTS nhan_vien_email_nv_key;

-- Ngày nghiệp vụ dùng múi giờ thống nhất của hệ thống.
DROP INDEX IF EXISTS uq_don_hang_phuc_vu_ngay;
CREATE UNIQUE INDEX uq_don_hang_phuc_vu_ngay
    ON don_hang (
        ma_cn,
        ((thoi_diem_tao AT TIME ZONE 'Asia/Ho_Chi_Minh')::date),
        so_phuc_vu
    );
