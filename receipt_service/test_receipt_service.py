import pytest
import fakeredis
from unittest.mock import patch


@pytest.fixture
def client():
    # Create a fake redis_client module
    fake_redis = fakeredis.FakeRedis(decode_responses=True)

    with patch("receipt_service.create_redis_client", return_value=fake_redis):
        import receipt_service
        receipt_service.app.config["TESTING"] = True
        with receipt_service.app.test_client() as client:
            yield client


# Test that a receipt was submitted successfully to the database.
def test_receipt_success(client):
    from receipt_service import create_redis_client
    r = create_redis_client()

    response = client.post("/api/receipt", json={
        "receipt_id": "1",
        "products": ["milk", "bread", "butter"]
    })

    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"

    # Verify the data was actually stored in Redis
    stored = r.hget("receipt:1", "products")
    import json
    assert json.loads(stored) == ["milk", "bread", "butter"]


# Test writing a receipt when there are no products in the receipt.
# The service should return error 500
def test_receipt_missing_fields(client):
    response = client.post("/api/receipt", json={"receipt_id": "2"})
    assert response.status_code == 500
