"""Cung cấp DATABASE_URL cho test PostgreSQL; fixture không tự sửa database demo."""

import os
import pytest

@pytest.fixture
def database_url():
    value = os.getenv("DATABASE_URL")
    if not value:
        pytest.skip("DATABASE_URL is required for PostgreSQL integration tests")
    return value