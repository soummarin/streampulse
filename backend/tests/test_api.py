import pytest

pytest.importorskip("fastapi")


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok", "database": "up"}


def test_overview_numbers_come_from_data(client):
    j = client.get("/api/overview").json()
    assert j["total_orders"] == 4
    assert j["total_revenue"] == 120.0
    assert j["paid_revenue"] == 80.0
    assert j["average_order_value"] == 30.0
    assert j["active_customers"] == 3
    assert j["payment_success_rate"] == 0.5
    assert len(j["recent_transactions"]) == 4


def test_revenue_series_sums_match_overview(client):
    j = client.get("/api/revenue", params={"granularity": "hour"}).json()
    assert j["granularity"] == "hour"
    assert round(sum(p["revenue"] for p in j["points"]), 2) == 120.0
    assert sum(p["orders"] for p in j["points"]) == 4


def test_orders_pagination_and_filters(client):
    j = client.get("/api/orders", params={"page_size": 2, "page": 1}).json()
    assert j["total"] == 4 and len(j["items"]) == 2 and j["items"][0]["order_id"] == "O4"
    paid = client.get("/api/orders", params={"status": "paid"}).json()
    assert {o["order_id"] for o in paid["items"]} == {"O1", "O3"}
    assert client.get("/api/orders", params={"country": "gb"}).json()["total"] == 1


def test_top_products_sorted(client):
    items = client.get("/api/products/top", params={"metric": "revenue"}).json()["items"]
    assert [i["product_id"] for i in items] == ["P2", "P1"]
    assert items[0]["revenue"] == 90.0 and items[0]["conversion_rate"] == 0.1


def test_categories_share_sums_to_one(client):
    items = client.get("/api/categories").json()["items"]
    assert round(sum(i["share"] for i in items), 2) == 1.0


def test_countries(client):
    items = client.get("/api/countries").json()["items"]
    assert items[0]["country"] == "GB" or items[0]["country"] == "US"
    assert {i["country"] for i in items} == {"US", "GB"}


def test_payments_summary(client):
    s = client.get("/api/payments").json()["summary"]
    assert (s["total"], s["success"], s["failed"], s["paid_amount"]) == (2, 1, 1, 20.0)
    assert s["success_rate"] == 0.5


def test_customers_new_vs_returning(client):
    j = client.get("/api/customers", params={"granularity": "day"}).json()
    assert j["top_customers"][0]["customer_id"] == "C1" and j["top_customers"][0]["revenue"] == 80.0
    assert j["new_customers"] + j["returning_customers"] == 3


def test_recent_events_and_filter(client):
    assert len(client.get("/api/events/recent").json()["items"]) == 4
    assert client.get("/api/events/recent", params={"event_type": "product_view"}).json()["items"] == []


def test_stream_status(client):
    j = client.get("/api/stream/status").json()
    assert j["status"] in {"healthy", "degraded", "down"}
    assert j["processed_total"] == 4 and j["invalid_total"] == 1


@pytest.mark.parametrize("path,params", [
    ("/api/orders", {"page": 0}), ("/api/orders", {"page_size": 1000}), ("/api/orders", {"status": "x"}),
    ("/api/revenue", {"granularity": "week"}),
    ("/api/overview", {"start": "2025-02-01T00:00:00Z", "end": "2025-01-01T00:00:00Z"}),
    ("/api/overview", {"start": "2020-01-01T00:00:00Z", "end": "2025-01-01T00:00:00Z"}),
    ("/api/products/top", {"limit": 0}),
])
def test_validation_errors_are_structured(client, path, params):
    r = client.get(path, params=params)
    assert r.status_code == 422
    assert r.json()["error"]["code"] in {"validation_error", "http_error"}


def test_sql_injection_attempt_is_inert(client):
    r = client.get("/api/products/top", params={"category": "x'; DROP TABLE orders;--"})
    assert r.status_code == 200 and r.json()["items"] == []
    assert client.get("/api/orders").json()["total"] == 4


def test_unknown_route_has_structured_404(client):
    r = client.get("/api/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "http_error"


def test_method_not_allowed_is_structured_and_keeps_allow_header(client):
    r = client.post("/api/overview")
    assert r.status_code == 405
    assert r.json()["error"]["code"] == "http_error"
    assert "GET" in r.headers.get("allow", "")


def test_error_handlers_cover_both_http_exception_classes():
    """Regression: handler must be registered for the Starlette base class."""
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from starlette.exceptions import HTTPException as StarletteHTTPException

    from app.errors import register_error_handlers

    app = FastAPI()
    register_error_handlers(app)

    @app.get("/fastapi-exc")
    def a():
        raise HTTPException(status_code=409, detail="conflict")

    @app.get("/starlette-exc")
    def b():
        raise StarletteHTTPException(status_code=418, detail="teapot")

    @app.get("/boom")
    def c():
        raise RuntimeError("x")

    c_ = TestClient(app, raise_server_exceptions=False)
    assert c_.get("/fastapi-exc").json() == {"error": {"code": "http_error", "message": "conflict", "details": None}}
    assert c_.get("/starlette-exc").json()["error"]["message"] == "teapot"
    assert c_.get("/missing").status_code == 404 and c_.get("/missing").json()["error"]["code"] == "http_error"
    r = c_.get("/boom")
    assert r.status_code == 500 and r.json()["error"]["code"] == "internal_error"
