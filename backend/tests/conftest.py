import os
from tempfile import TemporaryDirectory

import pytest

# Set these before importing the application. Its settings otherwise load developer .env credentials.
_test_dir = TemporaryDirectory(prefix="detective-tests-")
os.environ.update({
    "APP_ENV": "test",
    "ENABLE_DEMO_DATA": "true",
    "DATABASE_URL": "",
    "DATA_DIR": _test_dir.name,
    "UPLOAD_DIR": os.path.join(_test_dir.name, "uploads"),
    "SECRET_KEY": "deterministic-test-secret-aaaaaaaaaaaaaaaa",
    "GEMINI_API_KEY": "",
    "R2_ACCOUNT_ID": "",
    "R2_ACCESS_KEY_ID": "",
    "R2_SECRET_ACCESS_KEY": "",
    "R2_BUCKET_NAME": "",
    "CLOUDFLARE_ACCOUNT_ID": "",
    "CLOUDFLARE_IMAGES_API_TOKEN": "",
})


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    from app.core.config import get_settings
    from app.core.security import _RATE_BUCKETS
    from app.db.database import init_db

    monkeypatch.setattr(get_settings(), "data_dir", tmp_path)
    _RATE_BUCKETS.clear()
    init_db()
