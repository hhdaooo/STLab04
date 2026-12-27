"""API test REQ-08 đến REQ-12: đặt món, tồn kho, quyền sở hữu đơn, trạng thái và hợp đồng chung."""
import pytest
from jsonschema import validate
from schemas import ERROR, ORDER

class TestReq08CreateOrder:
    # TODO: 201, total = Σ quantity × price, biên quantity 1/10, 422 cho items sai
    def test_positive_create_order_calculates_total_correctly(self, api, sv1_headers, create_order):
        # Arrange: theo dữ liệu gốc Cơm gà (id=1) 35.000, Trà đào (id=6) 15.000
        items = [{"dish_id": 1, "quantity": 2}, {"dish_id": 6, "quantity": 1}]
        # Act
        r = api.post("/orders", json={"items": items}, headers=sv1_headers)
        # Assert
        assert r.status_code == 201
        assert r.headers.get("Location", "").startswith("/orders/")
        assert r.elapsed.total_seconds() < 0.5
        body = r.json()
        validate(body, ORDER)
        try:
          assert body["status"] == "PENDING"
          assert body["items"][0]["unit_price"] == 35_000
          assert body["items"][0]["line_total"] == 70_000
          assert body["items"][1]["line_total"] == 15_000
          assert body["total"] == 85_000
        finally:
          api.post(f"/orders/{body['id']}/cancel", headers=sv1_headers)
    @pytest.mark.parametrize("items", [
        [],
        [{"dish_id": 1, "quantity": 0}],
        [{"dish_id": 1, "quantity": 11}],
        [{"dish_id": 1, "quantity": 1}, {"dish_id": 1, "quantity": 2}],
        [{"dish_id": i, "quantity": 1} for i in range(1, 7)],
    ])
    def test_negative_invalid_items_returns_422(self, api, sv1_headers, items):
        r = api.post("/orders", json={"items": items}, headers=sv1_headers)
        assert r.status_code == 422
        validate(r.json(), ERROR)

    def test_negative_staff_cannot_create_order_returns_403(self, api, staff_headers):
        r = api.post("/orders", json={"items": [{"dish_id": 1, "quantity": 1}]}, headers=staff_headers)
        assert r.status_code == 403
        validate(r.json(), ERROR)


class TestReq09Stock:
    # TODO: trừ đúng kho; vượt kho -> 409 và KHÔNG trừ kho món nào (kiểm tra state)
    def test_positive_order_decrements_stock(self, api, create_dish, create_order):
        dish = create_dish(stock=10)
        create_order(items=[{"dish_id": dish["id"], "quantity": 3}])
        assert api.get(f"/dishes/{dish['id']}").json()["stock"] == 7

    def test_edge_order_exact_remaining_stock_sets_zero_and_unavailable(self, api, create_dish, create_order):
        dish = create_dish(stock=2)
        create_order(items=[{"dish_id": dish["id"], "quantity": 2}])
        after = api.get(f"/dishes/{dish['id']}").json()
        assert after["stock"] == 0
    
    def test_negative_out_of_stock_must_not_deduct_any_dish_in_order(self, api, sv1_headers, create_dish):
        dish_a = create_dish(stock=10)
        dish_b = create_dish(stock=1)
        # Act
        r = api.post("/orders", json={"items": [
            {"dish_id": dish_a["id"], "quantity": 2},
            {"dish_id": dish_b["id"], "quantity": 2},
        ]}, headers=sv1_headers)
        # Assert
        assert r.status_code == 409
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "OUT_OF_STOCK"
        assert body["error"]["dish_id"] == dish_b["id"]
        # Kiểm tra cả hai món đều giữ nguyên tồn kho
        assert api.get(f"/dishes/{dish_a['id']}").json()["stock"] == 10
        assert api.get(f"/dishes/{dish_b['id']}").json()["stock"] == 1


class TestReq10OrderOwnership:
    # TODO: chủ đơn/STAFF xem được, SV khác 403, không token 401
    def test_positive_owner_and_staff_can_view_order(self, api, sv1_headers, staff_headers, create_order):
        order = create_order(headers=sv1_headers)
        for hdrs in (sv1_headers, staff_headers):
            r = api.get(f"/orders/{order['id']}", headers=hdrs)
            assert r.status_code == 200
            validate(r.json(), ORDER)
    
    def test_negative_other_student_cannot_view_order(self, api, sv1_headers, sv2_headers, create_order):
        order = create_order(headers=sv1_headers)
        r = api.get(f"/orders/{order['id']}", headers=sv2_headers)
        assert r.status_code == 403
        validate(r.json(), ERROR)

    def test_negative_no_token_cannot_view_order(self, api, create_order):
        order = create_order()
        assert api.get(f"/orders/{order['id']}").status_code == 401


class TestReq11Cancel:
    # TODO: hủy trả lại kho, hủy 2 lần 409, SV khác 403
    def test_positive_owner_cancel_pending_restores_stock(self, api, sv1_headers, create_dish, create_order):
        dish = create_dish(stock=10)
        order = create_order(headers=sv1_headers, items=[{"dish_id": dish["id"], "quantity": 4}])
        assert api.get(f"/dishes/{dish['id']}").json()["stock"] == 6
        r = api.post(f"/orders/{order['id']}/cancel", headers=sv1_headers)
        assert r.status_code == 200
        assert r.json()["status"] == "CANCELLED"
        assert api.get(f"/dishes/{dish['id']}").json()["stock"] == 10
    
    def test_negative_cancel_twice_returns_409(self, api, sv1_headers, create_order):
        order = create_order(headers=sv1_headers)
        assert api.post(f"/orders/{order['id']}/cancel", headers=sv1_headers).status_code == 200
        r2 = api.post(f"/orders/{order['id']}/cancel", headers=sv1_headers)
        assert r2.status_code == 409
        assert r2.json()["error"]["code"] == "INVALID_STATUS"

    def test_negative_other_student_cannot_cancel_order(self, api, sv1_headers, sv2_headers, create_order):
        # BOLA test: SV2 hủy đơn của SV1 -> phải 403 (bắt DEF-05)
        order = create_order(headers=sv1_headers)
        r = api.post(f"/orders/{order['id']}/cancel", headers=sv2_headers)
        assert r.status_code == 403
        assert api.get(f"/orders/{order['id']}", headers=sv1_headers).json()["status"] == "PENDING"


class TestReq12StatusAndContract:
    # TODO: chuyển trạng thái, JSON, thời gian, lỗi không lộ traceback, không 5xx
    def test_positive_staff_transitions_pending_to_preparing_to_done(self, api, staff_headers, create_order):
        order = create_order()
        r1 = api.patch(f"/orders/{order['id']}/status", json={"status": "PREPARING"}, headers=staff_headers)
        assert r1.status_code == 200
        assert r1.json()["status"] == "PREPARING"
        r2 = api.patch(f"/orders/{order['id']}/status", json={"status": "DONE"}, headers=staff_headers)
        assert r2.status_code == 200
        assert r2.json()["status"] == "DONE"
        assert r1.elapsed.total_seconds() < 0.5
        assert r2.elapsed.total_seconds() < 0.5
    
    def test_negative_invalid_status_transition_returns_409(self, api, staff_headers, create_order):
        order = create_order()
        r = api.patch(f"/orders/{order['id']}/status", json={"status": "DONE"}, headers=staff_headers)
        assert r.status_code == 409
        assert r.elapsed.total_seconds() < 0.5
        assert r.json()["error"]["code"] == "INVALID_TRANSITION"

    @pytest.mark.parametrize("method,path,kwargs", [
        ("GET", "/dishes", {"params": {"limit": "abc"}}),
        ("GET", "/dishes", {"params": {"limit": ""}}),
        ("GET", "/dishes/notanumber", {}),
        ("POST", "/auth/login", {"data": "{bad", "headers": {"Content-Type": "application/json"}}),
        ("POST", "/dishes", {"json": {"name": "x"}}),
    ])
    def test_edge_never_5xx_and_json_error_without_traceback(self, api, method, path, kwargs):
        r = api.request(method, path, **kwargs)
        assert r.status_code < 500
        assert r.elapsed.total_seconds() < 0.5
        assert "application/json" in r.headers.get("Content-Type", "")
        assert "Traceback" not in r.text
        validate(r.json(), ERROR)
