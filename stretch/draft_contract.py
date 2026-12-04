import argparse
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.contracts import load_contract
from lib.io import canonical, read_jsonl, write_json, write_text
from lib.llm import draft
from lib.paths import CONTRACTS, DATA, RESULTS
from stretch.draft_review import review

SAMPLE_LIMIT = 50
FENCE = re.compile(r"^```(?:ya?ml)?\s*$", re.M)


def run(out):
    """Nhận thư mục results cần ghi bản nháp, đối chiếu và usage.
    Trả danh sách vấn đề từ bản nháp so với hợp đồng chuẩn.
    Xử lý YAML sai hoặc YAML bọc trong code fence. Mặc định mock.
    Mẫu tối đa 50 lần nhận cho bản nháp mock có 4 sai lệch.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và B-M1 s97.
    """
    # Chỉ đưa trường nghiệp vụ không chứa văn bản tự do; delivery_note có thể mang PII.
    fields = ("order_id", "customer_id", "status", "amount_vnd", "currency", "event_at")
    sample = [{k: row["after"].get(k) for k in fields}
              for row in read_jsonl(DATA / "integration/order_events.jsonl")[:SAMPLE_LIMIT]]
    messages = [
        {"role": "system", "content": "Bạn viết hợp đồng dữ liệu ODCS 3.2.0 dạng YAML. Chỉ trả YAML."},
        {"role": "user", "content": (
            "Viết hợp đồng ODCS 3.2.0 cho bảng orders: apiVersion v3.2.0, kind DataContract, id, version, "
            "schema là danh sách một object name orders với properties gồm name, logicalType, required, "
            "primaryKey, enum dạng [{value: ...}] và classification. Mẫu dữ liệu: " + canonical(sample))},
    ]
    reply = draft(messages, out)
    text = FENCE.sub("", reply.strip())
    write_text(out / "stretch/draft.odcs.yaml", text)
    try:
        issues = review(yaml.safe_load(text), load_contract(CONTRACTS / "orders.odcs.yaml"),
                        load_contract(CONTRACTS / "customers.odcs.yaml"))
    except (yaml.YAMLError, TypeError, KeyError, IndexError, AttributeError):
        issues = ["INVALID_DRAFT"]  # mô hình thật có thể trả YAML hỏng hoặc sai cấu trúc
    write_json(out / "stretch/draft_review.json", {"issues": issues, "sample_size": len(sample)})
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="So bản nháp ODCS với hợp đồng chuẩn")
    parser.add_argument("--out", type=Path, default=RESULTS)
    print("\n".join(run(parser.parse_args().out)))
