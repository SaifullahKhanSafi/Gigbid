import uuid
import pytest
from core import db
from apps.api.routers.routes import analytics


def test_analytics_reports_cloud_costs_instead_of_fixed_zero():
    user = "cost-test-" + uuid.uuid4().hex
    db.put(user, "run", "one", {"state": {"events": [{"usage": {"usd": 0.001}}, {"usage": {"usd": 0.002}}]}})
    db.put(user, "simulated_client_outcome", "one", {"stage": "ignored", "api_usd": 0.004})
    assert analytics(user)["api_usd"] == pytest.approx(0.007)
