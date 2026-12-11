"""Evidence for the report: timings, folder sizes and query plans, saved as we go."""
import json
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from src.config import METRICS


def folder_size(path):
    """Total bytes of the files under `path` (one file or a folder)."""
    path = Path(path)
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def record(name, **values):
    """Append one measurement to reports/metrics/metrics.jsonl."""
    METRICS.mkdir(parents=True, exist_ok=True)
    row = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "step": name, **values}
    with open(METRICS / "metrics.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(row)
    return row


@contextmanager
def timed(name, **values):
    """with timed("daily totals"): ...   records how long the block took."""
    t0 = time.time()
    yield
    record(name, seconds=round(time.time() - t0, 1), **values)


def save_plan(df, name):
    """Save df.explain('formatted') to reports/metrics/plans/<name>.txt."""
    folder = METRICS / "plans"
    folder.mkdir(parents=True, exist_ok=True)
    plan = df._jdf.queryExecution().explainString(
        df.sparkSession._jvm.org.apache.spark.sql.execution.ExplainMode.fromString("formatted"))
    (folder / f"{name}.txt").write_text(plan, encoding="utf-8")
    return plan
