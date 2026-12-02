-- Chỉ nạp trong schema test. Giá trị cố định giúp phát hiện báo cáo tự tính lại tiền/tồn.
CREATE FUNCTION fn_calculate_order_totals(text)
RETURNS TABLE(merchandise_amount numeric, actual_discount numeric, amount_due numeric,
              payment_status text, order_status text)
LANGUAGE sql AS $$ SELECT 90::numeric, 15::numeric, 75::numeric, trang_thai_tt::text,
                          trang_thai_don::text FROM don_hang WHERE ma_don = $1 $$;

CREATE FUNCTION fn_calculate_inventory(text, date, date)
RETURNS TABLE(branch_id text, ingredient_id text, received numeric, consumed numeric, remaining numeric, unit text)
LANGUAGE sql AS $$
    -- Số liệu giả theo ngày, dùng để kiểm luồng truyền bộ lọc và số dư đầu kỳ.
    SELECT b, n,
           coalesce(sum(r) FILTER (WHERE $2 IS NULL OR day >= $2), 0),
           coalesce(sum(c) FILTER (WHERE $2 IS NULL OR day >= $2), 0),
           sum(r - c), u
    FROM (VALUES ('CN1','NL1',date '2026-03-01',2::numeric,2::numeric,'g'),
                 ('CN1','NL1',date '2026-03-02',10,7,'g'),
                 ('CN1','NL1',date '2026-03-03',4,1,'g'),
                 ('CN2','NL1',date '2026-03-02',5,1,'g'),
                 ('CN3','NL1',date '2026-03-02',0,3,'g')) AS i(b,n,day,r,c,u)
    -- CN3 chỉ xuất hiện khi test ngưỡng tồn khởi tạo chi nhánh đó.
    JOIN chi_nhanh cn ON cn.ma_cn = i.b
    WHERE ($1 IS NULL OR b = $1) AND ($3 IS NULL OR day <= $3)
    GROUP BY b, n, u
$$;

INSERT INTO san_pham VALUES ('SP1','Trà','M','DO_UONG',NULL,'DANG_BAN',85),
                            ('SP2','Bánh','M','DO_AN_VAT',NULL,'DANG_BAN',20);
INSERT INTO nguyen_lieu VALUES ('NL1','Trà khô','g',NULL,'DANG_DUNG');
INSERT INTO ton VALUES ('CN1','NL1',4);
INSERT INTO don_hang (ma_don, thoi_diem_tao, so_phuc_vu, kenh_ban, trang_thai_don,
                      trang_thai_tt, thoi_diem_tt, ma_cn, ma_nv_lap) VALUES
('D1','2026-03-01 23:30+07',1,'TAI_CHO','HOAN_TAT','DA_THANH_TOAN','2026-03-01 17:01+00','CN1','NV1'),
('D2','2026-03-02 01:00+07',2,'TAI_CHO','NHAP','CHUA_THANH_TOAN',NULL,'CN1','NV1'),
('D3','2026-03-01 20:00+07',3,'MANG_DI','HOAN_TAT','DA_THANH_TOAN','2026-03-01 16:59+00','CN1','NV1'),
('D4','2026-03-02 02:00+07',4,'MANG_DI','DANG_CHE_BIEN','DA_THANH_TOAN','2026-03-02 03:00+07','CN2','NV2');
INSERT INTO dong_don VALUES ('D1',1,'SP1',1,40,NULL,NULL),('D1',2,'SP1',1,40,NULL,NULL),
                            ('D1',3,'SP2',1,10,NULL,NULL),('D2',1,'SP2',99,10,NULL,NULL);
