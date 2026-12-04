"""S13: xuất kết quả chất lượng thành metric Prometheus (Track 5 / Module 6: Prometheus + Grafana).

Job batch không sống đủ lâu để Prometheus scrape, nên mẫu chuẩn là đẩy lên Pushgateway
rồi Prometheus scrape Pushgateway với honor_labels: true. Bài này viết định dạng text exposition
bằng tay để hiểu nó; khi làm thật có thể dùng prometheus-client (CollectorRegistry + push_to_gateway).
"""
from datetime import datetime
import urllib.parse
import urllib.request


def _escape(value):
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


ACTION_LEVEL = {"PASS": 0, "WARN": 1, "QUARANTINE": 2, "HOLD": 3}


def render_metrics(rules: list, batch_action: str, finished_at: str) -> str:
    """Nhận kết quả luật [{"rule_id", "dimension", "pass_rate" (0–100 hoặc None), "eligible_count"}],
    hành động của batch (PASS/WARN/QUARANTINE/HOLD) và mốc kết thúc UTC "...Z".
    Trả văn bản text exposition 0.0.4, mỗi họ metric có dòng # HELP và # TYPE gauge:
    - n20_quality_rule_pass_ratio{dimension,rule_id}: pass_rate / 100, làm tròn 4 chữ số.
      Luật có pass_rate None (không có hàng đủ điều kiện) thì bỏ qua, không phát NaN.
    - n20_quality_rule_eligible_rows{dimension,rule_id}: eligible_count (mọi luật).
    - n20_quality_batch_action_level: theo ACTION_LEVEL.
    - n20_quality_last_success_timestamp_seconds: epoch giây của finished_at, chỉ khi batch PASS hoặc WARN.
    Nhãn sắp theo tên; giá trị nhãn thoát \\ thành \\\\, " thành \\" và xuống dòng thành \\n.
    Mẫu trong cùng họ sắp theo rule_id. Văn bản kết thúc bằng một ký tự xuống dòng.
    """
    def labels(rule):
        pairs = sorted({"dimension": rule["dimension"], "rule_id": rule["rule_id"]}.items())
        return "{" + ",".join(f'{k}="{_escape(v)}"' for k, v in pairs) + "}"

    ordered = sorted(rules, key=lambda r: r["rule_id"])
    families = [
        ("n20_quality_rule_pass_ratio", "Tỷ lệ đạt của luật chất lượng (0-1)",
         [(labels(r), round(r["pass_rate"] / 100, 4)) for r in ordered if r["pass_rate"] is not None]),
        ("n20_quality_rule_eligible_rows", "Số đơn vị đủ điều kiện của luật",
         [(labels(r), r["eligible_count"]) for r in ordered]),
        ("n20_quality_batch_action_level", "Mức hành động của batch: 0 PASS, 1 WARN, 2 QUARANTINE, 3 HOLD",
         [("", ACTION_LEVEL[batch_action])]),
    ]
    if batch_action in ("PASS", "WARN"):
        finished = datetime.fromisoformat(finished_at.replace("Z", "+00:00")).timestamp()
        families.append(("n20_quality_last_success_timestamp_seconds",
                         "Epoch giây của lần batch thành công gần nhất", [("", finished)]))
    lines = []
    for name, help_text, samples in families:
        lines += [f"# HELP {name} {help_text}", f"# TYPE {name} gauge"]
        lines += [f"{name}{label} {value}" for label, value in samples]
    return "\n".join(lines) + "\n"


def push_metrics(text: str, gateway_url: str, job: str = "n20_quality") -> int:
    """Tùy chọn, cần Pushgateway (compose profile obs). Gửi PUT {gateway_url}/metrics/job/{job}
    với Content-Type "text/plain; version=0.0.4". Trả mã HTTP. Chỉ chạy với địa chỉ 127.0.0.1.
    """
    if urllib.parse.urlparse(gateway_url).hostname != "127.0.0.1":
        raise ValueError("Chỉ đẩy metric tới 127.0.0.1")
    request = urllib.request.Request(f"{gateway_url.rstrip('/')}/metrics/job/{job}", data=text.encode(),
                                     method="PUT", headers={"Content-Type": "text/plain; version=0.0.4"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.status
