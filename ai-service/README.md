# ID7 – Dịch vụ AI xếp lịch học (Phát)

Tự xây dựng bằng Python + numpy, không dùng thư viện hoặc dịch vụ AI có sẵn.

| File | Nội dung |
|---|---|
| `model.py` | Logistic regression tự viết: sigmoid, log-loss, gradient descent, lưu/đọc trọng số |
| `synth_data.py` | Sinh dữ liệu giả lập để huấn luyện lúc chưa có dữ liệu thật (cold start) |
| `scheduler.py` | Đổi ngày/buổi rảnh thành khung giờ + CSP quay lui với heuristic MRV |
| `app.py` | Flask: `/schedule`, `/train`, `/scores`, `/health` |

## Chạy
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Lần đầu chạy sẽ tự huấn luyện bằng dữ liệu giả và lưu `model_weights.json` + `model_meta.json` (không commit).

## Test
```bash
python test_ai.py      # in "OK" từng test, cuối cùng "8/8 test qua"
```

## Thử bằng curl / Postman
```bash
# Ngày rảnh + buổi rảnh + môn (day: 0 = Thứ 2 ... 6 = Chủ nhật)
# Thứ 2 rảnh sáng và tối, Thứ 4 không chọn buổi = cả ngày, Thứ 6 chỉ ghi số = cả ngày
curl -X POST localhost:5000/schedule -H "Content-Type: application/json" -d "{\"free_days\":[{\"day\":0,\"parts\":[\"sang\",\"toi\"]},{\"day\":2,\"parts\":[]},4],\"subjects\":[{\"name\":\"Toan\",\"sessions\":2},{\"name\":\"Ly\",\"sessions\":1}],\"session_min\":90,\"study_min\":25,\"break_min\":5,\"priority\":\"Ly\"}"

# Huấn luyện lại (body: các dòng bảng sessions lấy từ Supabase)
curl -X POST localhost:5000/train -H "Content-Type: application/json" -d "{\"sessions\":[]}"

# Xác suất hoàn thành theo giờ (vẽ biểu đồ) + trained_at, test_accuracy
curl "localhost:5000/scores?day=2"
```

Mỗi buổi trong `plan` có: `day`, `day_name`, `start`, `end`, `subject`, `score`,
`cycles` = `max(1, session_min // (study_min + break_min))`, và `reason`:
1. môn ưu tiên → `"Mon uu tien"`
2. còn lại → `"Kha nang hoan thanh cao ({p}%)"`

## Buổi rảnh
| `parts` | Khung giờ |
|---|---|
| `sang` | 07:00–11:30 |
| `chieu` | 13:00–17:30 |
| `toi` | 18:30–22:30 |
| không chọn buổi nào (`parts` rỗng, hoặc chỉ ghi số thứ) | cả ngày 07:00–22:30 |

Tên buổi so sánh không phân biệt hoa/thường, có dấu/không dấu (`"Tối"` = `"toi"`). Buổi không có trong bảng → lỗi 400.

## Ràng buộc khi xếp lịch
- Mỗi buổi học nằm trọn trong một buổi rảnh đã chọn (khung bắt đầu cách nhau 30 phút).
- Các buổi không chồng nhau; tối đa 3 buổi mỗi ngày (`max_per_day`).
- Một môn tối đa 1 buổi mỗi ngày.
- MRV: xếp trước buổi còn ít khung hợp lệ nhất (hòa thì môn ưu tiên trước); trong mỗi buổi, thử khung có xác suất hoàn thành cao nhất trước.
- Môn ưu tiên (`priority`) được cộng 0.1 vào điểm khung khi giải CSP. Tên môn so sánh không phân biệt hoa/thường, có dấu/không dấu.
