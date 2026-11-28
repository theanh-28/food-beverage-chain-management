# Database specification

Physical identifiers are lowercase snake_case mappings of the report identifiers: `CHI_NHANH→chi_nhanh`, `NHAN_VIEN→nhan_vien`, `NHAN_VIEN_QUYEN→nhan_vien_quyen`, `PHAN_CONG→phan_cong`, `NHA_CUNG_CAP→nha_cung_cap`, `PHIEU_NHAP→phieu_nhap`, `CHI_TIET_NHAP→chi_tiet_nhap`, `NGUYEN_LIEU→nguyen_lieu`, `SAN_PHAM→san_pham`, `CONG_THUC→cong_thuc`, `TON→ton`, `DON_HANG→don_hang`, `DONG_DON→dong_don`. Attributes map similarly (`MaCN→ma_cn`, `ThoiDiemTao→thoi_diem_tao`).

The migration defines the report's PKs, candidate keys, FKs and single-row CHECKs. Money uses `numeric(14,2)`, quantity/recipe/stock threshold `numeric(14,3)`, timestamps `timestamptz`, dates `date`, and schedule times `time`. Status code values are constrained in DDL. `don_hang` service number is unique by branch and Bangkok calendar date. The mandatory CHI_NHANH/NHAN_VIEN cycle uses initially deferred foreign keys, so its two related records must be inserted in one transaction.

Derived values (totals, actual discount, stock) are not stored. Topping parent type, staffing coverage, management cycles, payment state transitions and historical immutability are intentionally module business constraints.
