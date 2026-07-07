import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
import database


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    """임시 DB로 치환하고 스키마 초기화. 실제 stock.db를 건드리지 않는다."""
    db_file = tmp_path / "test_stock.db"
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.init_db()
    return db_file
