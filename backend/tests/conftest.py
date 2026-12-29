import os
import sys
from pathlib import Path
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["ADMIN_INTEGRATION_API_KEY"] = "test-admin-key"
os.environ["ADMIN_INTEGRATION_HMAC_SECRET"] = "test-admin-hmac"
os.environ["PAYMENT_VERIFICATION_API_KEY"] = "test-payment-key"
os.environ["PAYMENT_VERIFICATION_HMAC_SECRET"] = "test-payment-hmac"
os.environ["RECEIPT_HANDOFF_API_KEY"] = "test-handoff-key"
os.environ["CLOUDINARY_CLOUD_NAME"] = "test-cloud"
os.environ["CLOUDINARY_API_KEY"] = "test-key"
os.environ["CLOUDINARY_API_SECRET"] = "test-secret"

from app.core.config import get_settings

get_settings.cache_clear()

from app.core.database import Base, get_db
from app.core.security import lookup_rate_limiter, public_rate_limiter
from app.main import app


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    public_rate_limiter._hits.clear()
    lookup_rate_limiter._hits.clear()

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with patch("app.services.n8n_service.httpx.Client") as mock_httpx:
        mock_httpx.return_value.__enter__.return_value.post.return_value.status_code = 200
        mock_httpx.return_value.__enter__.return_value.post.return_value.text = '{"ok":true}'
        with TestClient(app) as test_client:
            test_client.mock_httpx = mock_httpx
            yield test_client
    app.dependency_overrides.clear()
