"""API test REQ-04 đến REQ-07: đăng nhập, phân quyền STAFF, tạo/sửa/xóa món."""
import pytest
from jsonschema import validate

from conftest import account, dish_payload
from schemas import DISH, ERROR, LOGIN

class TestReq04Login:
    def test_negative_wrong_password_returns_401(self, api):
        r = api.post("/auth/login", json={**account("SV1"), "password": "sai"})
        assert r.status_code == 401
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "INVALID_CREDENTIALS"
        assert "access_token" not in body

    # TODO: positive theo vai trò, thiếu trường, khóa sau 3 lần sai (dùng SV3)
    @pytest.mark.parametrize("role_key,expected_role", [("STAFF", "STAFF"), ("SV1", "STUDENT")])
    def test_positive_login_returns_token_and_role(self, api, role_key, expected_role):
        r = api.post("/auth/login", json=account(role_key))
        assert r.status_code == 200
        assert r.elapsed.total_seconds() < 0.5
        body = r.json()
        validate(body, LOGIN)
        assert body["role"] == expected_role
    @pytest.mark.parametrize("payload,field", [
        ({"email": "sv01@edu.vn"}, "password"),
        ({"password": "abc"}, "email"),
        ({"email": 123, "password": "abc"}, "email"),
    ])
    def test_negative_missing_or_wrong_type_returns_422(self, api, payload, field):
        r = api.post("/auth/login", json=payload)
        assert r.status_code == 422
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["field"] == field

    def test_edge_lockout_after_3_failed_attempts_uses_sv3(self, api):
        creds = account("SV3")
        for _ in range(3):
            r = api.post("/auth/login", json={**creds, "password": "sai"})
            assert r.status_code == 401
        # Lần 4 đúng mật khẩu vẫn bị 429
        r4 = api.post("/auth/login", json=creds)
        assert r4.status_code == 429
        validate(r4.json(), ERROR)
        assert r4.json()["error"]["code"] == "TOO_MANY_ATTEMPTS"


class TestReq05StaffOnly:
    # TODO: 401 không token, 403 STUDENT cho POST/PATCH/DELETE; kiểm tra dữ liệu KHÔNG đổi
    @pytest.mark.parametrize("method,path,json_body", [
        ("POST", "/dishes", dish_payload()),
        ("PATCH", "/dishes/1", {"price": 40_000}),
        ("DELETE", "/dishes/1", None),
    ])
    def test_negative_no_token_returns_401(self, api, method, path, json_body):
        r = api.request(method, path, json=json_body)
        assert r.status_code == 401
        validate(r.json(), ERROR)

    @pytest.mark.parametrize("bad_auth", ["abc", "Bearer abc", "Bearer "])
    def test_negative_invalid_token_format_returns_401(self, api, bad_auth):
        r = api.post("/dishes", json=dish_payload(), headers={"Authorization": bad_auth})
        assert r.status_code == 401
        validate(r.json(), ERROR)

    def test_negative_student_cannot_create_dish(self, api, sv1_headers):
        before = api.get("/dishes", params={"limit": 20}).json()["total"]
        r = api.post("/dishes", json=dish_payload(), headers=sv1_headers)
        assert r.status_code == 403
        after = api.get("/dishes", params={"limit": 20}).json()["total"]
        assert after == before

    def test_negative_student_cannot_patch_dish(self, api, sv1_headers):
        before = api.get("/dishes/1").json()["price"]
        r = api.patch("/dishes/1", json={"price": 50_000}, headers=sv1_headers)
        assert r.status_code == 403
        assert api.get("/dishes/1").json()["price"] == before

    def test_negative_student_cannot_delete_dish(self, api, sv1_headers, create_dish):
        dish = create_dish()
        r = api.delete(f"/dishes/{dish['id']}", headers=sv1_headers)
        assert r.status_code == 403
        assert api.get(f"/dishes/{dish['id']}").status_code == 200


class TestReq06CreateDish:
    # TODO: 201 + Location, biên hợp lệ, 422 kèm field, 409 trùng tên, 400 JSON hỏng
    def test_positive_create_dish_returns_201_and_location(self, api, staff_headers):
        payload = dish_payload(price=25_000, stock=10)
        r = api.post("/dishes", json=payload, headers=staff_headers)
        assert r.status_code == 201
        loc = r.headers.get("Location", "")
        assert loc.startswith("/dishes/")
        body = r.json()
        validate(body, DISH)
        try:
          g = api.get(loc)
          assert g.status_code == 200
          assert g.json()["name"] == payload["name"]
        finally:
          api.delete(loc, headers=staff_headers)
    
    @pytest.mark.parametrize("price,stock", [(1_000, 0), (200_000, 500)])
    def test_edge_create_dish_valid_boundaries(self, api, create_dish, price, stock):
        dish = create_dish(price=price, stock=stock)
        assert dish["price"] == price
        assert dish["stock"] == stock

    @pytest.mark.parametrize("overrides,field", [
        ({"name": "A"}, "name"),
        ({"name": "A" * 61}, "name"),
        ({"category": "FASTFOOD"}, "category"),
        ({"price": 999}, "price"),
        ({"price": 201_000}, "price"),
        ({"price": 1_500}, "price"),
        ({"stock": -1}, "stock"),
        ({"stock": 501}, "stock"),
    ])
    def test_negative_create_dish_invalid_fields_returns_422(self, api, staff_headers, overrides, field):
        r = api.post("/dishes", json=dish_payload(**overrides), headers=staff_headers)
        assert r.status_code == 422
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["field"] == field

    def test_negative_create_dish_duplicate_name_case_insensitive(self, api, staff_headers):
        r = api.post("/dishes", json=dish_payload(name="cơm gà xối mỡ"), headers=staff_headers)
        assert r.status_code == 409
        assert r.json()["error"]["code"] == "DUPLICATE_NAME"

    def test_negative_create_dish_malformed_json_returns_400(self, api, staff_headers):
        r = api.post("/dishes", data="{broken", headers={**staff_headers, "Content-Type": "application/json"})
        assert r.status_code == 400
        assert r.json()["error"]["code"] == "INVALID_JSON"

    def test_negative_create_dish_wrong_content_type_returns_415(self, api, staff_headers):
        r = api.post("/dishes", data="name=abc", headers={**staff_headers, "Content-Type": "text/plain"})
        assert r.status_code == 415


class TestReq07UpdateDeleteDish:
    # TODO: PATCH một phần, DELETE 204 rồi 404, 409 DISH_IN_USE
    def test_positive_patch_partial_update(self, api, staff_headers, create_dish):
        dish = create_dish(price=20_000, stock=10)
        r = api.patch(f"/dishes/{dish['id']}", json={"price": 30_000}, headers=staff_headers)
        assert r.status_code == 200
        body = r.json()
        validate(body, DISH)
        assert body["price"] == 30_000
        assert body["name"] == dish["name"]
        assert body["category"] == dish["category"]
        assert body["stock"] == dish["stock"]
        assert api.get(f"/dishes/{dish['id']}").json()["price"] == 30_000

    def test_positive_delete_dish_returns_204_then_404(self, api, staff_headers):
        r_create = api.post("/dishes", json=dish_payload(), headers=staff_headers)
        assert r_create.status_code == 201
        did = r_create.json()["id"]
        r_del = api.delete(f"/dishes/{did}", headers=staff_headers)
        assert r_del.status_code == 204
        assert r_del.content == b""
        assert api.get(f"/dishes/{did}").status_code == 404

    def test_negative_delete_dish_in_pending_order_returns_409(self, api, staff_headers, create_dish, create_order):
        dish = create_dish(stock=5)
        create_order(items=[{"dish_id": dish["id"], "quantity": 1}])
        r = api.delete(f"/dishes/{dish['id']}", headers=staff_headers)
        assert r.status_code == 409
        assert r.json()["error"]["code"] == "DISH_IN_USE"
        assert api.get(f"/dishes/{dish['id']}").status_code == 200
