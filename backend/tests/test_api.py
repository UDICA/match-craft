import io
import os

import pytest
from httpx import ASGITransport, AsyncClient

# Override database URL before importing app
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_matchcraft.db"

from src.api.app import app  # noqa: E402
from src.database import engine  # noqa: E402
from src.models import Base  # noqa: E402


@pytest.fixture(autouse=True)
async def setup_db():
    """Create fresh tables for each test."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def test_health(client: AsyncClient):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


async def test_upload_csv(client: AsyncClient, tmp_path):
    csv_content = "first_name,last_name,email\nJohn,Smith,john@test.com\nJane,Doe,jane@test.com\n"
    files = {"file": ("test.csv", io.BytesIO(csv_content.encode()), "text/csv")}
    resp = await client.post("/datasets/upload", files=files)
    assert resp.status_code == 200
    data = resp.json()
    assert data["row_count"] == 2
    assert data["mode"] == "dedup"
    assert "first_name" in data["columns"]
    assert data["column_count"] == 3


async def test_upload_invalid_type(client: AsyncClient):
    files = {"file": ("test.txt", io.BytesIO(b"hello"), "text/plain")}
    resp = await client.post("/datasets/upload", files=files)
    assert resp.status_code == 400


async def test_upload_empty_csv(client: AsyncClient):
    csv_content = "col1,col2\n"
    files = {"file": ("empty.csv", io.BytesIO(csv_content.encode()), "text/csv")}
    resp = await client.post("/datasets/upload", files=files)
    assert resp.status_code == 400


async def test_profile_endpoint(client: AsyncClient):
    csv_content = (
        "first_name,email,phone\n"
        "John,john@test.com,555-1234\n"
        "Jane,jane@test.com,555-5678\n"
    )
    files = {"file": ("test.csv", io.BytesIO(csv_content.encode()), "text/csv")}
    upload_resp = await client.post("/datasets/upload", files=files)
    dataset_id = upload_resp.json()["dataset_id"]

    resp = await client.get(f"/datasets/{dataset_id}/profile")
    assert resp.status_code == 200
    data = resp.json()
    assert data["dataset_id"] == dataset_id
    assert len(data["columns"]) == 3

    types = {c["column_name"]: c["semantic_type"] for c in data["columns"]}
    assert types["first_name"] == "person_name"
    assert types["email"] == "email"
    assert types["phone"] == "phone"


async def test_profile_not_found(client: AsyncClient):
    resp = await client.get("/datasets/999/profile")
    assert resp.status_code == 404


async def test_upload_with_sampling(client: AsyncClient):
    """Upload a file that exceeds max_rows to verify sampling."""
    # Create a small override to test sampling behavior
    from src.config import settings
    original = settings.max_rows
    settings.max_rows = 5

    rows = "name,value\n" + "\n".join(f"row{i},{i}" for i in range(20))
    files = {"file": ("big.csv", io.BytesIO(rows.encode()), "text/csv")}
    resp = await client.post("/datasets/upload", files=files)
    assert resp.status_code == 200
    data = resp.json()
    assert data["was_sampled"] is True
    assert data["row_count"] == 5
    assert data["original_row_count"] == 20

    settings.max_rows = original
