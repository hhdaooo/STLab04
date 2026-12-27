"""Cấu hình chung cho test EduCanteen API: base URL, client có timeout, token, dữ liệu tự tạo và tự dọn."""
import itertools
import os

import pytest
import requests

BASE_URL = os.environ.get("API_BASE", "http://127.0.0.1:8000")
TIMEOUT = 5
_SEQ = itertools.count(1)

class ApiClient(requests.Session):
    """requests.Session gắn sẵn base URL và timeout."""

    def request(self, method, path, **kwargs):
        kwargs.setdefault("timeout", TIMEOUT)
        return super().request(method, BASE_URL + path, **kwargs)


@pytest.fixture(scope="session")
def api():
    with ApiClient() as client:
        yield client


def account(role):
    email, password = os.environ.get(f"{role}_EMAIL"), os.environ.get(f"{role}_PASSWORD")
    if not email or not password:
        pytest.exit(f"Chưa đặt biến môi trường {role}_EMAIL / {role}_PASSWORD")
    return {"email": email, "password": password}


def bearer(api, role):
    r = api.post("/auth/login", json=account(role))
    assert r.status_code == 200, f"Không đăng nhập được {role}: {r.text}"
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def staff_headers(api):
    return bearer(api, "STAFF")


@pytest.fixture(scope="session")
def sv1_headers(api):
    return bearer(api, "SV1")

# TODO 1: fixture sv2_headers (scope="session") cho tài khoản SV2
@pytest.fixture(scope="session")
def sv2_headers(api):
    return bearer(api, "SV2")

# TODO 2: hàm dish_payload(**changes) trả về body hợp lệ, mỗi lần một tên món mới
def dish_payload(**changes):
    """Trả về body tạo món hợp lệ, mỗi lần gọi một tên món mới không trùng lặp."""
    n = next(_SEQ)
    data = {
        "name": f"Món Test {n}",
        "category": "SNACK",
        "price": 25_000,
        "stock": 20,
    }
    data.update(changes)
    return data
# TODO 3: fixture factory create_dish: tạo món bằng API, ghi lại id, yield, sau test DELETE các món đã tạo
@pytest.fixture
def create_dish(api, staff_headers):
    """Factory tạo món qua API và tự động DELETE sau khi test kết thúc (kể cả khi FAIL)."""
    created_ids = []
    def _make(**changes):
        payload = dish_payload(**changes)
        r = api.post("/dishes", json=payload, headers=staff_headers)
        assert r.status_code == 201, f"Không tạo được món test: {r.status_code} {r.text}"
        dish = r.json()
        created_ids.append(dish["id"])
        return dish

    yield _make

    for did in reversed(created_ids):
        api.delete(f"/dishes/{did}", headers=staff_headers)
# TODO 4: fixture factory order(headers, items=None): đặt món, sau test hủy các đơn còn PENDING
@pytest.fixture
def create_order(api, sv1_headers):
    """Factory tạo đơn hàng và tự động hủy các đơn còn PENDING sau khi test kết thúc."""
    created_orders = []
    def _make(headers=None, items=None):
        hdrs = headers if headers is not None else sv1_headers
        body = {"items": items if items is not None else [{"dish_id": 1, "quantity": 1}]}
        r = api.post("/orders", json=body, headers=hdrs)
        assert r.status_code == 201, f"Không tạo được đơn test: {r.status_code} {r.text}"
        order = r.json()
        created_orders.append((order["id"], hdrs))
        return order

    yield _make

    for oid, hdrs in reversed(created_orders):
        r = api.get(f"/orders/{oid}", headers=hdrs)
        if r.status_code == 200 and r.json().get("status") == "PENDING":
            api.post(f"/orders/{oid}/cancel", headers=hdrs)
