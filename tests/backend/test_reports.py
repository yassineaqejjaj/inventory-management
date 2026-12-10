"""
Tests for reports API endpoints.

Each report is cross-checked against /api/orders with the same filters, so the
reports stay consistent with the rest of the app's global filter bar.
"""
import pytest

QUARTERLY_FIELDS = {"quarter", "total_orders", "total_revenue", "delivered_orders",
                    "avg_order_value", "fulfillment_rate"}
MONTHLY_FIELDS = {"month", "order_count", "revenue", "delivered_count"}

FILTER_CASES = [
    "warehouse=Tokyo",
    "category=Sensors",
    "status=Delivered",
    "month=2025-03",
    "month=Q2-2025",
    "warehouse=San Francisco&category=Power Supplies&status=Delivered",
]


def orders_for(client, query=""):
    response = client.get(f"/api/orders?{query}")
    assert response.status_code == 200
    return response.json()


class TestQuarterlyReports:
    """Test suite for /api/reports/quarterly."""

    def test_get_quarterly_reports(self, client):
        """Test getting all quarterly reports."""
        response = client.get("/api/reports/quarterly")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert [q["quarter"] for q in data] == ["Q1-2025", "Q2-2025", "Q3-2025", "Q4-2025"]
        for quarter in data:
            assert set(quarter) == QUARTERLY_FIELDS

    def test_quarterly_field_types(self, client):
        """Test that quarterly report fields have proper types and ranges."""
        for quarter in client.get("/api/reports/quarterly").json():
            assert isinstance(quarter["total_orders"], int)
            assert isinstance(quarter["delivered_orders"], int)
            assert isinstance(quarter["total_revenue"], (int, float))
            assert 0 <= quarter["delivered_orders"] <= quarter["total_orders"]
            assert 0 <= quarter["fulfillment_rate"] <= 100

    def test_quarterly_calculations(self, client):
        """Test averages and fulfillment rate are derived from the totals."""
        for quarter in client.get("/api/reports/quarterly").json():
            assert abs(quarter["avg_order_value"]
                       - quarter["total_revenue"] / quarter["total_orders"]) < 0.01
            expected_rate = quarter["delivered_orders"] / quarter["total_orders"] * 100
            assert abs(quarter["fulfillment_rate"] - expected_rate) < 0.1

    @pytest.mark.parametrize("query", FILTER_CASES)
    def test_get_quarterly_reports_with_filters(self, client, query):
        """Test that quarterly totals match /api/orders for the same filters."""
        orders = orders_for(client, query)
        response = client.get(f"/api/reports/quarterly?{query}")
        assert response.status_code == 200
        data = response.json()

        assert sum(q["total_orders"] for q in data) == len(orders)
        assert abs(sum(q["total_revenue"] for q in data)
                   - sum(o["total_value"] for o in orders)) < 0.05

    def test_quarterly_month_filter_limits_quarters(self, client):
        """Test that a month filter yields only that month's quarter."""
        data = client.get("/api/reports/quarterly?month=2025-05").json()
        assert [q["quarter"] for q in data] == ["Q2-2025"]

    def test_quarterly_all_filter_values_are_ignored(self, client):
        """Test that 'all' filter values return the unfiltered report."""
        unfiltered = client.get("/api/reports/quarterly").json()
        with_all = client.get(
            "/api/reports/quarterly?warehouse=all&category=all&status=all&month=all"
        ).json()
        assert with_all == unfiltered

    def test_quarterly_no_matches_returns_empty_list(self, client):
        """Test that filters with no matching orders return an empty list."""
        response = client.get("/api/reports/quarterly?warehouse=Nowhere")
        assert response.status_code == 200
        assert response.json() == []


class TestMonthlyTrends:
    """Test suite for /api/reports/monthly-trends."""

    def test_get_monthly_trends(self, client):
        """Test getting all monthly trends, sorted by month."""
        response = client.get("/api/reports/monthly-trends")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 12
        months = [m["month"] for m in data]
        assert months == sorted(months)
        for month in data:
            assert set(month) == MONTHLY_FIELDS
            assert len(month["month"]) == 7  # YYYY-MM

    def test_monthly_field_types(self, client):
        """Test that monthly trend fields have proper types and ranges."""
        for month in client.get("/api/reports/monthly-trends").json():
            assert isinstance(month["order_count"], int)
            assert isinstance(month["delivered_count"], int)
            assert isinstance(month["revenue"], (int, float))
            assert 0 <= month["delivered_count"] <= month["order_count"]
            assert month["revenue"] >= 0

    @pytest.mark.parametrize("query", FILTER_CASES)
    def test_get_monthly_trends_with_filters(self, client, query):
        """Test that monthly totals match /api/orders for the same filters."""
        orders = orders_for(client, query)
        response = client.get(f"/api/reports/monthly-trends?{query}")
        assert response.status_code == 200
        data = response.json()

        assert sum(m["order_count"] for m in data) == len(orders)
        assert {m["month"] for m in data} == {o["order_date"][:7] for o in orders}

    def test_monthly_quarter_filter(self, client):
        """Test that a quarter filter returns exactly its three months."""
        data = client.get("/api/reports/monthly-trends?month=Q3-2025").json()
        assert [m["month"] for m in data] == ["2025-07", "2025-08", "2025-09"]

    def test_monthly_status_filter_counts_only_that_status(self, client):
        """Test that filtering by Delivered makes every order a delivered one."""
        for month in client.get("/api/reports/monthly-trends?status=Delivered").json():
            assert month["delivered_count"] == month["order_count"]

    def test_reports_agree_with_each_other(self, client):
        """Test that quarterly and monthly reports cover the same orders and revenue."""
        quarterly = client.get("/api/reports/quarterly?warehouse=London").json()
        monthly = client.get("/api/reports/monthly-trends?warehouse=London").json()
        assert sum(q["total_orders"] for q in quarterly) == sum(m["order_count"] for m in monthly)
        assert abs(sum(q["total_revenue"] for q in quarterly)
                   - sum(m["revenue"] for m in monthly)) < 0.05
