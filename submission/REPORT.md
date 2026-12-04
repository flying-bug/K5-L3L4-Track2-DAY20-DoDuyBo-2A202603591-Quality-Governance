# Báo cáo công bố orders

Học viên: Do Duy Bo · MSSV 2A202603591

Trả lời năm câu R7 bằng kết quả của chính lần chạy đã nộp. Mỗi câu 3–6 câu văn, toàn báo cáo tối đa 2 trang. Nêu số đo hoặc ID, đường dẫn và cơ chế tạo kết quả.

Giữ các tiêu đề và viết câu trả lời ngay dưới dòng nguồn số liệu.

## R1 · Chất lượng và đối soát

Trên dữ liệu tích hợp, từng chiều có bao nhiêu đơn vị lỗi và action nào được áp dụng? Rule nào dùng `WARN` thay cho `HOLD`, và điều gì xảy ra nếu đổi mức? Vì sao Gold so theo nhóm? Dẫn chênh lệch O-1042.

Nguồn số liệu: `results/quality.json` (khóa `integration`), `results/integration.json`, `results/gate.json` (`hold.order_diffs`).

Trên lô tích hợp (`results/quality.json`, khóa `integration`), Q01 bắt 32/4054 đơn vị `order_id/source_seq` lệch ledger và Q02 bắt 8/2000 đơn lệch snapshot tại cutoff; cả hai là `ERROR` nên action `HOLD`. Q03 bắt 9/4252 lần nhận thiếu `customer_id` và Q04 bắt 27/4252 lần nhận sai kiểu hoặc miền giá trị, action `QUARANTINE`; `results/integration.json` ghi 107 hàng cách ly theo `(rule_id, run_id)`. Q05 có 162/4090 khóa nguồn trùng và Q06 có 60/4252 lần nhận trễ (tỷ lệ đạt 98,6% ≥ ngưỡng 95% nên `PASS`). Hai rule này dùng severity `WARN`: replay đã được dedup xử lý và trễ nhẹ không làm sai số tiền. Nếu nâng lên `ERROR/HOLD`, mọi lô có replay sẽ không được công bố. Gold so theo nhóm `(cutoff_utc, order_date_utc, region, currency)` vì đó là grain của Gold, và tổng cả lô có thể che sai lệch giữa các nhóm. Ở `results/gate.json`, O-1042 có 240.000 VND ở Silver nhưng 480.000 VND ở ứng viên, nhóm NORTH ngày 2026-12-03 lệch 2 hàng/460.000 VND so với 3 hàng/700.000 VND, nên cổng trả `HOLD / GROUP_MISMATCH` và con trỏ giữ `gold-prev`.

## R2 · Nguồn đối chứng

Chỉ ra một đơn cụ thể bị Q01 bắt nhưng qua Q04. Vì sao validity chưa đủ để bảo đảm accuracy và hệ thật cần nguồn đối chứng gì?

Nguồn số liệu: `results/quarantine.jsonl` (dòng `rule_id` = `Q01`), `data/integration/order_events.jsonl` (đọc dòng theo `raw_ref`), `data/integration/payments_ledger.csv`.

Đơn O-00141 bị Q01 bắt tại `ingest_id` `orders:0:816` (`raw_ref` `order_events.jsonl#L817`, `run_id` `ecdb7c50-584e-5ea2-90b8-f0f0f1323726` trong `results/quarantine.jsonl`). Bản ghi `source_seq=2` có `amount_vnd` 261.500 VND, trong khi `data/integration/payments_ledger.csv` ghi `O-00141,2,261000`. Lần nhận này không có trong `bad_ids` của Q04: số tiền là số nguyên không âm, trạng thái `paid` thuộc miền hợp lệ. Validity chỉ kiểm từng giá trị có đúng kiểu và miền hay không, nên không thể biết giá trị đúng là bao nhiêu. Accuracy cần một nguồn đối chứng độc lập: hệ thật nên đối soát số tiền với sổ thanh toán (ledger) theo `(order_id, source_seq)`, và trạng thái với snapshot của hệ nguồn tại cùng cutoff (`order_status_snapshot.csv`), đồng thời giữ `raw_ref` và `run_id` để truy vết ngược về Bronze.

## R3 · Hợp đồng và RACI

Giải thích ba kết quả bằng reason trong JUnit. Đề xuất version, thời gian giữ song song hai cột và người duyệt khi đổi `status` sang `order_status`. Ghi một dòng RACI từ ownership, có đúng một A. Nếu làm S2, đối chiếu với datacontract-cli.

Nguồn số liệu: `results/ci/results.xml`, `results/ci/summary.json`, `contracts/ownership.yaml`.

Trong `results/ci/results.xml`, ca `minor_rename` (1.4.0 → 1.5.0) bị `BREAKING_REQUIRES_MAJOR`, vì đổi tên `status` thành `order_status` gồm một REMOVE và một ADD bắt buộc, cả hai đều BREAKING. Ca `major_unapproved` (2.0.0) bị `MISSING_CONSUMER_APPROVAL`, vì registry phê duyệt lấy từ base không có đủ consumer với đúng `to_version` và SHA-256 của tệp candidate. Ca `major_approved` trả `PASS / MIGRATION_VERIFIED` với `fixture_check = PASS`. Hai ca đầu bị chặn trước bước fixture nên có `SKIPPED` (`results/ci/summary.json`). Đề xuất: phát hành 2.0.0, giữ song song `status` và `order_status` ít nhất 30 ngày, kèm migration alias `status → order_status`. Cả ba consumer bắt buộc trong `contracts/ownership.yaml` (`revenue_dashboard`, `cancel_training_set`, `orders_agent`) phải duyệt đúng digest của candidate. RACI thay đổi: `orders_owner` = A, `orders_steward` = R, `platform_custodian` = R, `privacy_officer` = C, các consumer = C; chỉ có một A là `orders_owner`.

## R4 · Lineage và độ phủ

Nêu run ID thật của `normalize_orders` và đường tới `serving.orders_agent/order_status`. Coverage 2/3 cho phép kết luận gì về view và cần sự kiện nào để xác nhận?

Nguồn số liệu: `results/lineage/deck/events.jsonl`, `results/lineage/deck/impact.json`, `results/lineage/full/impact.json`.

Job `normalize_orders` có runId `7924f02e-8cad-5692-bb04-7b3993fccb16`, trùng với `_ol_run_id` trên các hàng `results/lineage/deck/silver.jsonl`. Input `bronze.order_events` mang facet version `delta:14` từ manifest Day 19 (`results/lineage/deck/events.jsonl`). Đường cột tới view là `source.orders/status → bronze.order_events/after.status → silver.orders/status → serving.orders_agent/order_status`. Ca deck quan sát được 2/3 cạnh kỳ vọng (`results/lineage/deck/impact.json`). Vì vậy tác động từ Bronze tới `serving.orders_agent/order_status` là `CONFIRMED_IMPACT`, còn tác động từ `source.orders/status` chỉ là `POSSIBLE_IMPACT`, do cạnh Source → Bronze chưa có sự kiện. Muốn xác nhận cần thêm cặp sự kiện `START` rồi `COMPLETE` của job nạp Bronze, có column lineage `status → after.status`. Ca full có đủ cặp này nên đạt 3/3 và mọi mức đều là `CONFIRMED_IMPACT` (`results/lineage/full/impact.json`).

## R5 · Quyền đọc và lưu giữ

Đối chiếu một allow và một deny theo request ID. Nêu một ca detector báo nhầm hoặc bỏ sót, hoặc ghi rõ kết quả quan sát nếu không có lỗi. Nhãn hợp đồng bảo vệ gì khi detector bỏ sót? Dựa trên Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP, trường nào cần bảo vệ, view đáp ứng đến đâu và đề xuất giữ quarantine bao lâu? Dẫn điều khoản theo [LEGAL_NOTES](../docs/LEGAL_NOTES.md).

Nguồn số liệu: `results/audit.jsonl`, `results/access.json`, `results/pii.json` (`errors`), `docs/LEGAL_NOTES.md`.

Trong `results/audit.jsonl`, `req-01` của `agent_north` vùng NORTH nhận `ALLOW / ALLOW_REGION` với `row_count` 1. `req-03` của cùng principal xin vùng SOUTH bị `DENY / REGION_DENIED` với 0 hàng; `results/access.json` ghi 0 lượt SQL cho cả 6 request bị deny. Trên bộ span công khai, detector đạt 78 true positive, 0 false positive và 0 false negative (precision = recall = 1,0, `errors` rỗng trong `results/pii.json`), nên không quan sát được ca báo nhầm hay bỏ sót. Nếu detector bỏ sót, nhãn `restricted` trong `contracts/customers.odcs.yaml` vẫn bảo vệ `full_name`, `email`, `phone`, `national_id`, vì view `serving.orders_agent` không đưa ba cột `full_name`, `phone`, `national_id` vào projection, chỉ trả email đã che (`n***@orders.invalid`) và lọc theo vùng lấy từ registry. Rủi ro còn lại nằm ở `delivery_note` tự do, chỉ được che bằng detector. Theo Nghị định 356/2025/NĐ-CP Điều 3 khoản 1, 7 và 11, họ tên, số điện thoại, số định danh và thông tin liên kết được với người cụ thể như email đều cần bảo vệ. Luật 91/2025/QH15 Điều 3 khoản 2–4 và Nghị định 356 Điều 9 khoản 2 điểm b–c yêu cầu lưu đúng mục đích, trong thời gian phù hợp. Đề xuất giữ quarantine tối đa 30 ngày để đối soát rồi xóa hoặc hủy, trừ khi có legal hold; hồ sơ vi phạm giữ tối thiểu 5 năm theo Điều 29 khoản 1. Thời hạn 30 ngày là đề xuất của nhóm, cần Legal xác nhận.
