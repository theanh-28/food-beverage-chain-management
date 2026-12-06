"""Migration runner nhỏ, có thứ tự và phát hiện file đã áp dụng bị sửa."""

from hashlib import sha256
from pathlib import Path
import os

import psycopg

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database" / "migrations"


def checksum(path: Path) -> str:
    """Băm byte gốc; cả thay đổi comment trong migration cũng làm checksum khác."""

    return sha256(path.read_bytes()).hexdigest()


def main() -> None:
    """Áp migration có thứ tự, bỏ qua file đã áp dụng và từ chối file bị sửa."""

    url = os.environ.get("DATABASE_URL")
    if not url:
        raise SystemExit("DATABASE_URL là bắt buộc")
    with psycopg.connect(url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())")
            cursor.execute("ALTER TABLE schema_migrations ADD COLUMN IF NOT EXISTS checksum varchar(64)")
            cursor.execute("SELECT name, checksum FROM schema_migrations")
            applied = dict(cursor.fetchall())
            for path in sorted(MIGRATIONS.glob("[0-9][0-9][0-9]_*.sql")):
                # Không chạy lại migration cũ; checksum bảo vệ lịch sử schema.
                digest = checksum(path)
                if path.name in applied:
                    if applied[path.name] is not None and applied[path.name] != digest:
                        raise RuntimeError(f"Migration đã áp dụng bị thay đổi: {path.name}")
                    if applied[path.name] is None:
                        cursor.execute("UPDATE schema_migrations SET checksum = %s WHERE name = %s", (digest, path.name))
                    continue
                # Một file migration là đơn vị nguyên tử; lỗi sẽ rollback cả file và dấu vết áp dụng.
                cursor.execute(path.read_text(encoding="utf-8"))
                cursor.execute("INSERT INTO schema_migrations (name, checksum) VALUES (%s, %s)", (path.name, digest))
                print(f"Đã áp dụng {path.name}")


if __name__ == "__main__":
    main()
