import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import duckdb
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.harness import ci_matrix
from lib.io import read_jsonl, read_yaml, write_json
from lib.paths import CONTRACTS, FIXTURES, RESULTS, ROOT, SCHEMAS

CLI = "datacontract-cli[duckdb]==1.2.12"
CASES = {"minor_rename": "minor_rename", "major_unapproved": "major", "major_approved": "major"}
DUCKDB_TYPES = {"string": "VARCHAR", "integer": "BIGINT", "boolean": "BOOLEAN"}
EXPLANATION = (
    "datacontract-cli chỉ so cấu trúc hai hợp đồng (breaking) và kiểm dữ liệu khớp schema (ci). "
    "breaking báo đổi tên status là phá tương thích ở cả ba ca vì nó không biết version, phê duyệt hay "
    "migration. ci đạt ở cả ba ca vì dữ liệu fixture khớp schema candidate. Cổng core thêm điều kiện "
    "tổ chức: bump major, phê duyệt của mọi consumer bắt buộc gắn SHA-256 candidate và migration, "
    "nên cùng một thay đổi cho BLOCK, BLOCK rồi PASS."
)


def _cli():
    if os.environ.get("LAB_DCC_BIN"):
        return [os.environ["LAB_DCC_BIN"]]
    if shutil.which("uv") is None:
        raise RuntimeError("Thiếu uv để chạy datacontract-cli; cài uv hoặc đặt LAB_DCC_BIN")
    return ["uv", "tool", "run", "--python", "3.12", "--from", CLI, "datacontract"]


def _env():
    return os.environ | {"PYTHONUTF8": "1", "NO_COLOR": "1"}


def _changes(text):
    # Bảng rich của DCC: giữ mức độ, loại và vị trí của từng thay đổi.
    rows = []
    for line in text.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("│").split("│")]
        if len(cells) > 3 and cells[0] in ("ERROR", "WARNING"):
            rows.append(" ".join(cells[:2] + cells[3:4]))
    return rows


def _load_table(path, contract, rows):
    schema = contract["schema"][0]
    columns = [(col["name"], DUCKDB_TYPES[col["logicalType"]]) for col in schema["properties"]]
    # File DuckDB cần tương thích bản DuckDB của adapter DCC.
    con = duckdb.connect(str(path), config={"storage_compatibility_version": "v1.4.0"})
    try:
        con.execute(f"CREATE TABLE {schema['name']} ({', '.join(f'{n} {t}' for n, t in columns)})")
        con.executemany(f"INSERT INTO {schema['name']} VALUES ({', '.join('?' for _ in columns)})",
                        [[row.get(name) for name, _ in columns] for row in rows])
    finally:
        con.close()


def run(out):
    """Nhận thư mục đích cho JUnit và JSON parity.
    Trả danh sách kết quả DCC và core theo ca, đồng thời ghi out/dcc_parity.json dạng
    {"cases": [{"case", "core", "breaking_exit", "ci_exit", ...}], "explanation": "..."}.
    Báo lỗi rõ nếu thiếu CLI. Ghi kết quả CLI kể cả khi phát hiện breaking.
    Ghi 3 ca đối chiếu cho 1 minor và 2 major.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s38–s44.
    """
    command = _cli()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as tmp:
        core = ci_matrix(Path(tmp) / "core")
    rows = read_jsonl(FIXTURES / "cp3/orders_v2.jsonl")
    cases = []
    for case, candidate in CASES.items():
        with TemporaryDirectory() as tmp:
            contract = read_yaml(FIXTURES / f"cp3/{candidate}.odcs.yaml")
            database = Path(tmp) / "lab.duckdb"
            _load_table(database, contract, rows)
            contract["servers"] = [{"server": "lab", "type": "duckdb", "database": str(database)}]
            local = Path(tmp) / f"{candidate}.odcs.yaml"
            local.write_text(yaml.safe_dump(contract, sort_keys=False, allow_unicode=True), encoding="utf-8")
            breaking = subprocess.run([*command, "breaking", str(CONTRACTS / "orders.odcs.yaml"),
                                       str(FIXTURES / f"cp3/{candidate}.odcs.yaml")],
                                      capture_output=True, text=True, encoding="utf-8", env=_env())
            junit = out / f"dcc_{case}.xml"
            ci = subprocess.run([*command, "ci", str(local), "--server", "lab", "--output-format", "junit",
                                 "--output", str(junit)],
                                capture_output=True, text=True, encoding="utf-8", env=_env())
            if junit.is_file():  # bỏ đường dẫn tạm (có tên người dùng máy) khỏi bằng chứng nộp
                junit.write_text(junit.read_text(encoding="utf-8").replace(str(tmp), "<tmp>")
                                 .replace(Path(tmp).as_posix(), "<tmp>"), encoding="utf-8")
        cases.append({"case": case, "core": core[case].decision, "core_reason": core[case].reason,
                      "breaking_exit": breaking.returncode, "ci_exit": ci.returncode,
                      "junit": junit.name, "breaking_changes": _changes(breaking.stdout)})
    write_json(out / "dcc_parity.json", {"cases": cases, "explanation": EXPLANATION})
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chạy so chéo datacontract-cli")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch")
    run(parser.parse_args().out)
