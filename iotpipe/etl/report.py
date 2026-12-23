"""Pretty-print the analytics layer: python -m iotpipe.etl.report"""
from __future__ import annotations

from ..config import load
from ..db import connect

# Shared with iotpipe/dashboard.py so both views read the tables the same way.
QUALITY_SQL = "SELECT * FROM fct_ingestion_quality"
HEALTH_COLS = ["device_id", "total_readings", "last_seen", "last_battery_v", "status"]
HEALTH_SQL = f"SELECT {', '.join(HEALTH_COLS)} FROM dim_device_health ORDER BY device_id"
REJECTED_SQL = "SELECT substr(reason, 1, 60) AS reason, COUNT(*) AS n FROM dead_letter GROUP BY 1 ORDER BY n DESC"
LINEAGE_SQL = ("SELECT DISTINCT source, target FROM gov_lineage "
               "WHERE run_id = (SELECT MAX(run_id) FROM gov_lineage) ORDER BY source, target")


def table(rows: list[dict], cols: list[str]) -> str:
    def f(v):
        return f"{v:.2f}" if isinstance(v, float) else str(v)
    w = {c: max(len(c), *(len(f(r[c])) for r in rows)) if rows else len(c) for c in cols}
    line = "  ".join(c.ljust(w[c]) for c in cols)
    return "\n".join([line, "  ".join("-" * w[c] for c in cols)] +
                     ["  ".join(f(r[c]).ljust(w[c]) for c in cols) for r in rows])


def main():
    db = connect(load().db_url)
    print("\n== Ingestion reconciliation ==")
    q = db.query(QUALITY_SQL)
    print(table(q, list(q[0])))
    print("\n== Device health ==")
    print(table(db.query(HEALTH_SQL), HEALTH_COLS))
    print("\n== Anomalies by type ==")
    print(table(db.query("SELECT anomaly_type, COUNT(*) AS n FROM fct_anomalies GROUP BY anomaly_type"), ["anomaly_type", "n"]))
    print("\n== Rejected messages by reason ==")
    print(table(db.query(REJECTED_SQL), ["reason", "n"]))
    print("\n== Lineage (latest run) ==")
    print(table(db.query(LINEAGE_SQL), ["source", "target"]))
    db.close()


if __name__ == "__main__":
    main()
