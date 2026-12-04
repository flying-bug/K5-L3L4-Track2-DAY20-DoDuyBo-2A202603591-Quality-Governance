import argparse
import os
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.io import canonical, read_jsonl, write_json
from lib.paths import RESULTS
from lib.runevent import NAMESPACE, validate


def replay(events, url, out):
    """Nhận đường dẫn JSONL, địa chỉ API và tệp JSON kết quả.
    Trả danh sách mã HTTP đã nhận (theo thứ tự event) và ghi kèm danh sách job vào tệp out.
    Xác thực schema mỗi event trước khi gửi. Phân biệt lỗi HTTP với mã 200 hoặc 201.
    Ca full gửi 8 event. Run A nhận 8 mã HTTP 201.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch7 s75–s82.
    """
    rows = read_jsonl(events)
    for event in rows:
        validate(event)  # schema sai thì dừng trước khi gửi bất kỳ event nào
    codes = []
    for event in rows:
        request = Request(url, data=json.dumps(event).encode("utf-8"), method="POST",
                          headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=30) as response:
                codes.append(response.status)
        except HTTPError as error:
            raise RuntimeError(f"Marquez trả HTTP {error.code} cho {event['job']['name']}") from error
        if codes[-1] not in (200, 201):
            raise RuntimeError(f"Marquez trả HTTP {codes[-1]} cho {event['job']['name']}")
    parts = urlsplit(url)
    jobs_url = f"{parts.scheme}://{parts.netloc}/api/v1/namespaces/{quote(NAMESPACE, safe='')}/jobs"
    with urlopen(jobs_url, timeout=30) as response:
        jobs = json.load(response)["jobs"]
    sent = {event["job"]["name"]: event["run"]["runId"] for event in rows}
    write_json(out, {"http_codes": codes, "jobs": [{
        "name": job["name"], "latest_run_id": (job.get("latestRun") or {}).get("id"),
        "jsonl_run_id": sent.get(job["name"]),
        "inputs": sorted(d["name"] for d in job.get("inputs", [])),
        "outputs": sorted(d["name"] for d in job.get("outputs", [])),
    } for job in sorted(jobs, key=lambda j: j["name"])]})
    return codes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phát lại RunEvent vào Marquez")
    parser.add_argument("--events", type=Path, default=RESULTS / "lineage/full/events.jsonl")
    port = int(os.environ.get("LAB_PORT_BASE", 29200)) + 1
    parser.add_argument("--url", default=f"http://127.0.0.1:{port}/api/v1/lineage")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch/marquez_jobs.json")
    args = parser.parse_args()
    replay(args.events, args.url, args.out)
