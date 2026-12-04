"""S11: lineage cấp orchestrator. Mô phỏng sự kiện mà provider OpenLineage của Airflow 3 phát ra.

Một DAG run có job tên dag_id, jobType DAG. Mỗi task có job tên "{dag_id}.{task_id}", jobType TASK,
và facet parent trỏ về DAG run (root cũng là DAG run). Nhờ đó Marquez/DataHub nối task với DAG.
Hằng số và hàm kiểm nằm ở stretch/ol_facets.py; runId dùng lib.clock.run_id(batch, job).
"""
from copy import deepcopy
from datetime import timedelta

from lib.clock import parse_utc, run_id
from lib.runevent import to_wire
from lib.types import RunContext
from stretch.ol_facets import JOB_TYPE_SCHEMA, NAMESPACE, PARENT_SCHEMA, PRODUCER


def _dataset(name):
    return {"namespace": NAMESPACE, "name": name, "facets": {}}



def dag_run_events(dag_id: str, logical_date: str, tasks: list, failed_task: str | None = None) -> list:
    """Nhận dag_id, logical_date UTC dạng "...Z", danh sách task theo thứ tự chạy
    [{"task_id", "inputs": [tên dataset], "outputs": [tên dataset]}] và task lỗi (nếu có).
    Trả danh sách RunEvent 2-0-2 theo thứ tự thời gian:
    DAG START, rồi mỗi task START và COMPLETE (task lỗi phát FAIL, các task sau không chạy),
    cuối cùng DAG COMPLETE hoặc FAIL.

    Quy ước:
    - batch = "{dag_id}/{logical_date}"; runId = run_id(batch, tên job).
    - eventTime = logical_date + i giây, i là chỉ số sự kiện trong danh sách (0, 1, 2, ...).
    - job.facets.jobType: processingType "BATCH", integration "AIRFLOW", jobType "DAG" hoặc "TASK".
    - Sự kiện task có run.facets.parent: run.runId và job của DAG, root cũng trỏ về DAG run.
    - Dataset dùng namespace NAMESPACE, facets rỗng. Sự kiện DAG không có inputs/outputs.
    Mọi facet có _producer = PRODUCER và _schemaURL đúng phiên bản. validate_full phải qua.

    Khi bị kẹt, xem docs/STRETCH.md mục S11 và tài liệu Airflow OpenLineage "Job hierarchy".
    """
    batch = f"{dag_id}/{logical_date}"
    start = parse_utc(logical_date)
    dag_run = run_id(batch, dag_id)
    dag_job = {"namespace": NAMESPACE, "name": dag_id}
    parent = {"_producer": PRODUCER, "_schemaURL": PARENT_SCHEMA, "run": {"runId": dag_run}, "job": dag_job,
              "root": {"run": {"runId": dag_run}, "job": dag_job}}
    events = []

    def emit(job_name, event_type, kind, inputs=(), outputs=()):
        name = job_name if kind == "DAG" else f"{dag_id}.{job_name}"
        context = RunContext(run_id(batch, name), name, start + timedelta(seconds=len(events)))
        event = to_wire(context, event_type, [_dataset(n) for n in inputs], [_dataset(n) for n in outputs])
        event["job"]["facets"]["jobType"] = {"_producer": PRODUCER, "_schemaURL": JOB_TYPE_SCHEMA,
                                             "processingType": "BATCH", "integration": "AIRFLOW",
                                             "jobType": kind}
        if kind == "TASK":
            event["run"]["facets"]["parent"] = deepcopy(parent)
        events.append(event)

    emit(dag_id, "START", "DAG")
    for task in tasks:
        emit(task["task_id"], "START", "TASK", task["inputs"])
        if task["task_id"] == failed_task:
            emit(task["task_id"], "FAIL", "TASK", task["inputs"])
            emit(dag_id, "FAIL", "DAG")
            return events
        emit(task["task_id"], "COMPLETE", "TASK", task["inputs"], task["outputs"])
    emit(dag_id, "COMPLETE", "DAG")
    return events


def derive_task_graph(events: list) -> list:
    """Nhận danh sách sự kiện do dag_run_events tạo.
    Chỉ xét sự kiện COMPLETE của task (có facet parent). Một cạnh nối task A → task B khi một output
    của A là input của B và cả hai cùng DAG run. Trả [{"upstream", "downstream", "dataset"}]
    với upstream/downstream là tên job, sắp theo (upstream, downstream, dataset).
    """
    done = [e for e in events if e["eventType"] == "COMPLETE" and "parent" in e["run"]["facets"]]
    edges = set()
    for up in done:
        for down in done:
            if up is down or up["run"]["facets"]["parent"]["run"]["runId"] != \
                    down["run"]["facets"]["parent"]["run"]["runId"]:
                continue
            shared = {d["name"] for d in up["outputs"]} & {d["name"] for d in down["inputs"]}
            edges |= {(up["job"]["name"], down["job"]["name"], name) for name in shared}
    return [{"upstream": u, "downstream": d, "dataset": n} for u, d, n in sorted(edges)]
