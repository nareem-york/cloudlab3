import pytest
import fakeredis
import json
import pandas as pd
from unittest.mock import patch, MagicMock


@pytest.fixture
def client():
    # Fake redis_client module
    fake_redis = fakeredis.FakeRedis(decode_responses=True)
    import sys
    sys.modules.pop("rules_service", None)

    with patch("rules_service.create_redis_client", return_value=fake_redis):
        import rules_service
        rules_service.app.config["TESTING"] = True
        with rules_service.app.test_client() as client:
            yield client

# Test the successful calculation of rules
def test_rules_success(client):
    # Import the mocked redis client
    from rules_service import create_redis_client
    r = create_redis_client()

    # Prepare fake Redis receipts (stored as JSON strings under the "receipt" hash)
    r.hset("receipt", "receipt:1", json.dumps(["milk", "bread", "butter"]))
    r.hset("receipt", "receipt:2", json.dumps(["bread", "butter", "diapers"]))
    r.hset("receipt", "receipt:3", json.dumps(["milk", "beer"]))

    # Use the following to mock apriori + association_rules
    # We do not need to test the algorithm as it is not always deterministic
    with patch("rules_service.apriori") as mock_apriori, \
         patch("rules_service.association_rules") as mock_rules:

        # Return a minimal frequent_itemsets DataFrame
        mock_apriori.return_value = pd.DataFrame({"support": [0.5], "itemsets": [frozenset(["bread"])]})

        # Return a minimal rules DataFrame with the expected columns
        mock_rules.return_value = pd.DataFrame({
            "antecedents": [frozenset(["bread"])],
            "consequents": [frozenset(["butter"])],
            "support": [0.5],
            "confidence": [0.8],
            "lift": [1.2],
        })

        response = client.get("/api/rules")
        assert response.status_code == 200
        data = response.get_json()
        assert isinstance(data, list)
        assert len(data) == 1
        assert data[0]["antecedents"] == ["bread"]
        assert data[0]["consequents"] == ["butter"]

# Test the attempt to determine rules without receipts in the database
# The service should still return HTTP:200, but an empty response
def test_rules_no_receipts(client):
    from rules_service import create_redis_client
    r = create_redis_client()

    # Redis returns no receipts (nothing stored in the hash)

    # Use the following to mock apriori + association_rules
    # We do not need to test the algorithm as it is not always deterministic
    with patch("rules_service.apriori") as mock_apriori, \
         patch("rules_service.association_rules") as mock_rules:

        mock_apriori.return_value = pd.DataFrame(columns=["support", "itemsets"])
        mock_rules.return_value = pd.DataFrame(columns=["antecedents", "consequents", "support", "confidence", "lift"])

        response = client.get("/api/rules")
        assert response.status_code == 200
        data = response.get_json()
        assert data == []
