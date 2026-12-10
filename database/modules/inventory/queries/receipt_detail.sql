-- Thành tiền chỉ suy diễn khi đọc; giữ numeric đầy đủ trước khi mã hóa vào JSONB.
-- line_amount là chuỗi thập phân trong JSON để API không làm mất độ chính xác.
SELECT r.*,
       coalesce(detail.lines, '[]'::jsonb) AS lines,
       coalesce(detail.total_amount, 0::numeric) AS total_amount
FROM vw_inventory_receipt r
LEFT JOIN LATERAL (
    SELECT jsonb_agg(
               jsonb_build_object(
                   'ingredient_id', d.ma_nl,
                   'ingredient_name', n.ten_nl,
                   'unit', n.don_vi_tinh,
                   'quantity', d.so_luong_nhap,
                   'unit_price', d.don_gia_nhap,
                   'line_amount', (d.so_luong_nhap * d.don_gia_nhap)::text
               ) ORDER BY d.ma_nl
           ) AS lines,
           sum(d.so_luong_nhap * d.don_gia_nhap) AS total_amount
    FROM chi_tiet_nhap d
    JOIN nguyen_lieu n ON n.ma_nl = d.ma_nl
    WHERE d.so_phieu = r.receipt_id
) detail ON true
WHERE r.receipt_id = %(receipt_id)s;
