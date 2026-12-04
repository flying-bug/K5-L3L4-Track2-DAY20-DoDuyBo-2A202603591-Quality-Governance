# Phản tư kỹ thuật

| Nội dung | Ghi nhận |
|---|---|
| Một quyết định kỹ thuật đã đổi sau phép kiểm. Ghi tên phép kiểm và thay đổi. | Q03 (`test_diagnostic_bad_ids_and_denominators[Q03]`): `trim` của DuckDB chỉ bỏ dấu cách nên `customer_id` gồm tab hoặc xuống dòng vẫn lọt; đổi sang `regexp_matches(customer_id, '^\s*$')` để bắt mọi ký tự trắng. |
| Một giới hạn còn lại và tình huống ảnh hưởng đến kết quả. | Che PII trong `delivery_note` chỉ dựa vào regex của `find_pii_spans`. Số điện thoại viết theo dạng ngoài bảng POLICY (ví dụ nhiều dấu cách liền nhau, số quốc tế) hoặc họ tên trong ghi chú sẽ không bị che và có thể tới agent. |
| Mức dùng AI theo RULES, công cụ và phần đã dùng nếu có, cùng cách tự kiểm. | AI được dùng ở mức hỗ trợ (sinh mã và văn bản): Claude Code hỗ trợ soạn mã CP1–CP5, bước CI và phần mở rộng S1, S2, S4–S14 và file Rego S3, Copilot hỗ trợ soạn nháp báo cáo, Claude hỗ trợ đối chiếu số liệu. Tôi tự đọc hiểu yêu cầu và tài liệu, tự chạy và kiểm chứng toàn bộ bằng `python run.py check CP1`…`CP5`, `python run.py all`, `python evaluate.py` (điểm D 85/85), tự rà lại mã, kết quả trong `results/` và nội dung báo cáo, và chịu trách nhiệm giải thích mọi phần đã nộp. |
