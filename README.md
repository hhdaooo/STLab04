# STLab04 – REST API Testing & Automation (EduCanteen)

Dự án thực hành kiểm thử tự động REST API (**API Testing**) bằng **Python + Pytest + Requests + JSON Schema** trên môi trường **Google Colab** cho hệ thống đặt món căn tin **EduCanteen** (bao phủ đầy đủ 12 Requirements).

---

## 1. Cấu trúc thư mục Repository

```text
├── 23110008_VuongThiHongDao_STLab04.ipynb   # Google Colab Notebook đã chạy và lưu đầy đủ output
├── 23110008_VuongThiHongDao_STLab04.pdf     # Báo cáo tổng hợp kết quả kiểm thử, Defect, Problem Solving & Interview
├── canteen_api.py                           # Mã nguồn API EduCanteen gốc (phiên bản v1 chứa 5 lỗi gốc làm bằng chứng)
├── canteen_api_v1.py                        # Bản sao lưu mã nguồn v1 để đối chiếu
├── canteen_api_v2.py                        # Mã nguồn API EduCanteen đã áp dụng 5 bản vá lỗi (phiên bản v2)
├── api_server.py                            # Tiện ích khởi động / tắt / restart Uvicorn server nền phục vụ test
├── schemas.py                               # Định nghĩa JSON Schema (DISH, DISH_PAGE, LOGIN, ORDER, ERROR)
├── conftest.py                              # Cấu hình dùng chung: ApiClient, biến môi trường, token fixtures, factory có yield
├── test_dishes.py                           # Bộ API test cho REQ-01 đến REQ-03 (phân trang, lọc, chi tiết món)
├── test_staff.py                            # Bộ API test cho REQ-04 đến REQ-07 (đăng nhập, phân quyền STAFF, tạo/sửa/xóa món)
├── test_orders.py                           # Bộ API test cho REQ-08 đến REQ-12 (tạo/xem/hủy đơn, tồn kho, hợp đồng chung)
├── test_report.py                           # Công cụ tự động chạy pytest, đọc junit.xml và xuất báo cáo đa định dạng
├── reports/
│   ├── v1/                                  # Kết quả Test Report lần 1 trên bản gốc v1 (73 PASS, 8 FAIL)
│   └── v2/                                  # Kết quả Regression Test Report trên bản đã sửa v2 (81 PASS, 0 FAIL)
└── README.md                                # Hướng dẫn cấu trúc và cách tái hiện quy trình chạy trên Google Colab
```

---

## 2. Hướng dẫn tái hiện quy trình chạy trên Google Colab (Từ môi trường sạch)

Để tái hiện toàn bộ quá trình từ cài đặt thư viện, bật server, chạy API test lần 1 (`v1`), vá lỗi, chạy kiểm thử hồi quy (`v2`) đến kiểm thử đột biến (`Mutant Testing`), thực hiện tuần tự các bước sau:

### Bước 1: Mở Notebook trên Google Colab
1. Truy cập [https://colab.research.google.com](https://colab.research.google.com).
2. Chọn **File --> Upload notebook** và tải lên file `23110008_VuongThiHongDao_STLab04.ipynb` từ repository này (hoặc mở trực tiếp từ GitHub trên Colab).

### Bước 2: Chạy tuần tự các Cell từ trên xuống dưới
Nhấn `Shift + Enter` (hoặc **Runtime --> Run all**) để chạy lần lượt từng bước sau:

1. **Cell 1 – Chuẩn bị môi trường & biến môi trường:**
   - Cài đặt các thư viện cần thiết: `fastapi`, `uvicorn`, `requests`, `jsonschema`, `pytest`, `pytest-html`, `openpyxl`, `matplotlib`, `pandas`.
   - Khởi tạo các biến môi trường (`API_BASE`, `STAFF_EMAIL`, `STAFF_PASSWORD`, `SV1_EMAIL`, `SV2_EMAIL`, `SV3_EMAIL`...) – không viết cứng thông tin xác thực trong code test.
2. **Cell 2 – Khai báo danh mục 12 Requirements:**
   - Khởi tạo từ điển `REQUIREMENTS` (`REQ-01` đến `REQ-12`) để phục vụ việc lập bảng truy vết (Traceability Matrix).
3. **Cell 3 – Tạo mã nguồn API gốc (`canteen_api.py` v1) & `api_server.py`:**
   - Ghi nội dung FastAPI EduCanteen phiên bản v1 (chưa sửa lỗi) và công cụ quản lý server nền (`start_server`, `stop_server`, `restart_server`).
4. **Cell 4 – Tạo `schemas.py` và `conftest.py`:**
   - Định nghĩa JSON Schema cho toàn bộ response và các fixture dùng chung (`api` client có timeout, `staff_headers`/`sv1_headers`/`sv2_headers` với `scope="session"`, và factory fixture `create_dish`/`create_order` có `yield` để tự tạo và tự dọn dữ liệu).
5. **Cell 5 – Tạo bộ API Test (`test_dishes.py`, `test_staff.py`, `test_orders.py`):**
   - Ghi 3 file kiểm thử tự động bao phủ **81 test cases** (18 Positive, 49 Negative, 14 Edge) theo chuẩn **Arrange – Act – Assert (AAA)** với đủ **5 lớp assertion** (Status, Header, Giá trị & side effect, JSON Schema, Thời gian phản hồi `< 500 ms`).
6. **Cell 6 – Chạy `pytest` trên từng file test (`canteen_api` v1):**
   - Khởi động lại server sạch (`restart_server`) trước mỗi lượt chạy để quan sát kết quả từng nhóm chức năng (`test_dishes.py`: 3 failed, `test_staff.py`: 1 failed, `test_orders.py`: 4 failed).
7. **Cell 7 – Tạo công cụ xuất báo cáo (`test_report.py`) & Xuất Test Report lần 1 (`reports/v1`):**
   - Chạy `build_report("EduCanteen API v1", ...)` để xuất tự động `test_report.xlsx`, `dashboard.html`, `pytest_report.html`, `test_execution.csv`, `junit.xml` và biểu đồ `chart.png` vào thư mục **`reports/v1`**.
8. **Cell 8 – Lưu bản cũ (`canteen_api_v1.py`) & Áp dụng bản sửa lỗi (`canteen_api_v2.py`):**
   - Sao lưu bản gốc thành `canteen_api_v1.py`, sau đó áp dụng **5 bản vá lỗi** (`DEF-01` → `DEF-05`) tại các hàm `public`, `list_dishes`, `delete_dish`, `create_order`, `cancel_order`.
9. **Cell 9 – Chạy Regression Testing & Xuất Test Report lần 2 (`reports/v2`):**
   - Chạy lại toàn bộ 81 test cases trên `canteen_api_v2.py`, xuất báo cáo vào **`reports/v2`** (`81/81 PASS`, `0 FAIL`, `0 BLOCKED`) và hiển thị bảng so sánh `v1` vs `v2`.
10. **Cell 10 – Kiểm thử đột biến (Mutant Testing) trên bản v2:**
    - Tạo 6 bản mã nguồn bị làm hỏng có chủ đích (`M1` đến `M6`) trong file tạm và chạy lại toàn bộ bộ test để xác nhận cả **6/6 mutant đều bị tiêu diệt (`KILLED`)**.
11. **Cell 11 – Nén thư mục báo cáo (`reports`):**
    - Đóng gói toàn bộ kết quả trong `reports/v1` và `reports/v2` thành file `.zip` để tải về máy.

---

## 3. Tóm tắt kết quả đạt được

| Phiên bản | Executed | PASS | FAIL | BLOCKED | Pass Rate | Req Covered | Avg Response Time |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **EduCanteen API v1** | 81 | 73 | 8 | 0 | 90.1% | 12/12 | 8.7 ms (11.8 ms ở lượt 1) |
| **EduCanteen API v2** | 81 | 81 | 0 | 0 | **100.0%** | **12/12** | **9.6 ms** |

- **Số lỗi phát hiện trên v1:** 5 lỗi gốc trong mã nguồn (`DEF-01` → `DEF-05`), gây ra **8 test case `FAIL`** ở `REQ-01`, `REQ-03`, `REQ-05`, `REQ-09`, `REQ-11`, `REQ-12`.
- **Chất lượng bộ test (Mutant Testing):** **6/6 mutant bị tiêu diệt (`KILLED` – 100%)**.
