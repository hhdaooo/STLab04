"""API test REQ-01 đến REQ-03. Quy ước: lớp TestReqNN..., hàm test_positive_/negative_/edge_..."""
import pytest
from jsonschema import validate

from schemas import DISH, DISH_PAGE, ERROR


class TestReq01Pagination:
    def test_positive_default_page_has_5_items(self, api):
        r = api.get("/dishes")                                  # Act
        assert r.status_code == 200
        assert "application/json" in r.headers.get("Content-Type", "")
        assert r.elapsed.total_seconds() < 0.5
        body = r.json()
        validate(body, DISH_PAGE) 
        assert body["page"] == 1
        assert body["limit"] == 5                            
        assert len(body["items"]) == 5
        assert body["total"] == 10
        assert body["total_pages"] == 2                      
        # TODO: validate schema DISH_PAGE, kiểm tra page, limit, total, total_pages

    # TODO: edge cho page/limit, negative 422 bằng parametrize
    def test_edge_page_2_continues_after_page_1(self, api):
        p1 = api.get("/dishes", params={"page": 1, "limit": 5}).json()["items"]
        r = api.get("/dishes", params={"page": 2, "limit": 5})
        assert r.status_code == 200
        body = r.json()
        validate(body, DISH_PAGE)
        assert len(body["items"]) == 5
        ids1 = {d["id"] for d in p1}
        ids2 = {d["id"] for d in body["items"]}
        assert ids1.isdisjoint(ids2)

    @pytest.mark.parametrize("limit", [1, 20])
    def test_edge_limit_boundaries_valid(self, api, limit):
        r = api.get("/dishes", params={"limit": limit})
        assert r.status_code == 200
        body = r.json()
        validate(body, DISH_PAGE)
        assert body["limit"] == limit
        assert len(body["items"]) <= limit

    def test_edge_page_beyond_total_returns_empty(self, api):
        r = api.get("/dishes", params={"page": 99, "limit": 5})
        assert r.status_code == 200
        body = r.json()
        validate(body, DISH_PAGE)
        assert body["items"] == []

    @pytest.mark.parametrize("params,field", [
        ({"page": 0}, "page"),
        ({"page": -1}, "page"),
        ({"page": "abc"}, "page"),
        ({"limit": 0}, "limit"),
        ({"limit": 21}, "limit"),
        ({"limit": "abc"}, "limit"),
        ({"limit": ""}, "limit"),
    ])
    def test_negative_invalid_pagination_returns_422(self, api, params, field):
        r = api.get("/dishes", params=params)
        assert r.status_code == 422
        assert "application/json" in r.headers.get("Content-Type", "")
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "INVALID_PARAM"
        assert body["error"]["field"] == field


class TestReq02Filter:
    # TODO
    @pytest.mark.parametrize("category", ["RICE", "rice", " Noodle ", "DRINK", "SNACK"])
    def test_positive_filter_category_case_insensitive(self, api, category):
        r = api.get("/dishes", params={"category": category, "limit": 20})
        assert r.status_code == 200
        body = r.json()
        validate(body, DISH_PAGE)
        expected = category.strip().upper()
        assert body["total"] > 0
        assert all(d["category"] == expected for d in body["items"])

    def test_positive_filter_available_true_excludes_zero_stock(self, api):
        r = api.get("/dishes", params={"available": "true", "limit": 20})
        assert r.status_code == 200
        body = r.json()
        validate(body, DISH_PAGE)
        assert all(d["stock"] > 0 and d["available"] is True for d in body["items"])
        assert all(d["id"] != 8 for d in body["items"])  # Nước cam có stock = 0

    def test_negative_unknown_category_returns_422(self, api):
        r = api.get("/dishes", params={"category": "PIZZA"})
        assert r.status_code == 422
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "INVALID_PARAM"
        assert body["error"]["field"] == "category"

class TestReq03DishDetail:
    # TODO: schema, available, 404, id không phải số
    def test_positive_get_existing_dish_schema_and_available(self, api):
        r = api.get("/dishes/1")
        assert r.status_code == 200
        assert "application/json" in r.headers.get("Content-Type", "")
        assert r.elapsed.total_seconds() < 0.5
        body = r.json()
        validate(body, DISH)
        assert body["id"] == 1
        assert body["stock"] > 0
        assert body["available"] is True

    def test_edge_zero_stock_dish_must_have_available_false(self, api):
        r = api.get("/dishes/8")
        assert r.status_code == 200
        body = r.json()
        validate(body, DISH)
        assert body["stock"] == 0
        assert body["available"] is False

    def test_negative_non_existent_dish_returns_404(self, api):
        r = api.get("/dishes/9999")
        assert r.status_code == 404
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "DISH_NOT_FOUND"

    @pytest.mark.parametrize("raw_id", ["abc", "-1", "1.5"])
    def test_negative_non_numeric_dish_id_returns_422(self, api, raw_id):
        r = api.get(f"/dishes/{raw_id}")
        assert r.status_code == 422
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "INVALID_PARAM"
