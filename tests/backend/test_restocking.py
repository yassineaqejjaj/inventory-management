"""
Tests for restocking order API endpoints.
"""
import pytest

import main


@pytest.fixture(autouse=True)
def reset_restocking_orders():
    """Clear in-memory restocking orders so each test starts empty."""
    main.restocking_orders.clear()
    yield
    main.restocking_orders.clear()


class TestDemandRestockingFields:
    """Test suite for restocking fields on demand forecasts."""

    def test_demand_forecast_cost_and_lead_time_types(self, client):
        """Test that every forecast has a positive unit cost and lead time."""
        response = client.get("/api/demand")
        data = response.json()

        for forecast in data:
            assert isinstance(forecast["unit_cost"], (int, float))
            assert isinstance(forecast["lead_time_days"], int)
            assert forecast["unit_cost"] > 0
            assert forecast["lead_time_days"] > 0


class TestRestockingOrderEndpoints:
    """Test suite for restocking order endpoints."""

    def test_get_restocking_orders_empty(self, client):
        """Test that no restocking orders exist before any are submitted."""
        response = client.get("/api/restocking-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_restocking_order(self, client):
        """Test submitting a restocking order."""
        response = client.post(
            "/api/restocking-orders",
            json={"items": [{"sku": "WDG-001", "quantity": 10}], "budget": 1000},
        )
        assert response.status_code == 201

        order = response.json()
        assert order["status"] == "Submitted"
        assert order["order_number"].startswith("RST-")
        assert order["budget"] == 1000
        assert len(order["items"]) == 1

        item = order["items"][0]
        assert item["sku"] == "WDG-001"
        assert item["name"] == "Industrial Widget Type A"
        assert item["quantity"] == 10

    def test_restocking_order_uses_server_prices(self, client):
        """Test that line totals use forecast unit costs."""
        forecasts = {f["item_sku"]: f for f in client.get("/api/demand").json()}

        response = client.post(
            "/api/restocking-orders",
            json={"items": [
                {"sku": "WDG-001", "quantity": 10},
                {"sku": "GSK-203", "quantity": 4},
            ]},
        )
        order = response.json()

        expected_total = (
            10 * forecasts["WDG-001"]["unit_cost"]
            + 4 * forecasts["GSK-203"]["unit_cost"]
        )
        for item in order["items"]:
            assert abs(item["unit_cost"] - forecasts[item["sku"]]["unit_cost"]) < 0.01
            assert abs(item["line_total"] - item["quantity"] * item["unit_cost"]) < 0.01
        assert abs(order["total_cost"] - expected_total) < 0.01

    def test_restocking_order_lead_time_calculation(self, client):
        """Test that order lead time is the slowest item's lead time."""
        forecasts = {f["item_sku"]: f for f in client.get("/api/demand").json()}

        response = client.post(
            "/api/restocking-orders",
            json={"items": [
                {"sku": "GSK-203", "quantity": 1},
                {"sku": "MTR-304", "quantity": 1},
            ]},
        )
        order = response.json()

        expected = max(
            forecasts["GSK-203"]["lead_time_days"],
            forecasts["MTR-304"]["lead_time_days"],
        )
        assert order["lead_time_days"] == expected

    def test_restocking_order_dates_format(self, client):
        """Test that expected delivery is submit date plus lead time."""
        from datetime import datetime, timedelta

        response = client.post(
            "/api/restocking-orders",
            json={"items": [{"sku": "WDG-001", "quantity": 1}]},
        )
        order = response.json()

        submitted = datetime.fromisoformat(order["submitted_date"])
        expected_delivery = datetime.fromisoformat(order["expected_delivery"])
        assert expected_delivery - submitted == timedelta(days=order["lead_time_days"])

    def test_get_restocking_orders_newest_first(self, client):
        """Test that submitted orders are listed newest first."""
        for sku in ["WDG-001", "BRG-102"]:
            client.post("/api/restocking-orders", json={"items": [{"sku": sku, "quantity": 1}]})

        response = client.get("/api/restocking-orders")
        data = response.json()

        assert len(data) == 2
        assert data[0]["items"][0]["sku"] == "BRG-102"
        assert data[1]["items"][0]["sku"] == "WDG-001"

    def test_create_restocking_order_over_budget(self, client):
        """Test that an order above the budget is rejected and not stored."""
        response = client.post(
            "/api/restocking-orders",
            json={"items": [{"sku": "MTR-304", "quantity": 10}], "budget": 100},
        )
        assert response.status_code == 400
        assert "budget" in response.json()["detail"].lower()

        assert client.get("/api/restocking-orders").json() == []

    def test_create_restocking_order_unknown_sku(self, client):
        """Test that an unknown SKU is rejected."""
        response = client.post(
            "/api/restocking-orders",
            json={"items": [{"sku": "NOPE-999", "quantity": 1}]},
        )
        assert response.status_code == 400
        assert "NOPE-999" in response.json()["detail"]

    def test_create_restocking_order_invalid_input(self, client):
        """Test that empty orders and non-positive quantities fail validation."""
        empty = client.post("/api/restocking-orders", json={"items": []})
        assert empty.status_code == 422

        zero_qty = client.post(
            "/api/restocking-orders",
            json={"items": [{"sku": "WDG-001", "quantity": 0}]},
        )
        assert zero_qty.status_code == 422
