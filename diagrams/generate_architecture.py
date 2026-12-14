"""StreamFlow Analytics: system architecture diagram.

Usage:  python generate_architecture.py [output.excalidraw]

Draws only what exists in this repository: the event source on the left, the data path from left to right on the main
line (Kafka -> Flink -> PostgreSQL bronze/silver/gold), the fraud branch and the orchestration below it, and monitoring
and delivery on the right. Dashed box = code or manifest in the repository, not wired into the pipeline yet.

Requires the diagram-generation kit (`.claude/kb/diagram-generation/geradores`: estilo_arquitetura.py,
excalidraw_base.py and the logos KB). Set DIAGRAM_KIT to its path or keep the kit inside a parent `.claude` folder.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_kit = os.environ.get("DIAGRAM_KIT") or next(
    (
        str(p / ".claude/kb/diagram-generation/geradores")
        for p in Path(__file__).resolve().parents
        if (p / ".claude/kb/diagram-generation/geradores").is_dir()
    ),
    None,
)
if not _kit:
    raise SystemExit(
        "diagram-generation kit not found: set DIAGRAM_KIT=<.claude/kb/diagram-generation/geradores>"
    )
sys.path.insert(0, _kit)

from estilo_arquitetura import (  # noqa: E402
    BH,
    LAYER,
    SOFT,
    T,
    area,
    arrow,
    b,
    comp,
    container,
    note,
    person,
    save,
    source,
    vline,
)

OUT = (
    Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("architecture.excalidraw")
)

# ------------------------------------------------------------------------------------------------ areas
Y0, Y1 = 40, 1070
SEP1, SEP2 = 300, 1520
vline(SEP1, Y0, Y1)
vline(SEP2, Y0, Y1)
T(40, Y0, "SOURCE", size=16)
area(330, Y0, "DATA PLATFORM · K3s, single node", logo="kubernetes")
T(SEP2 + 30, Y0, "MONITORING AND DELIVERY", size=16)

# ------------------------------------------------------------------------------------------------ main line
MAIN_Y = 220
MY = MAIN_Y + BH / 2

gen = source(30, 245, 210, 90, "E-commerce transactions", "Python generator (synthetic data)")

raw = comp(330, MAIN_Y, "transactions.raw", "Kafka 3.8", logo="kafka")
proc = comp(560, MAIN_Y, "Parse and validate", "Flink 1.20", logo="flink")

container(770, MAIN_Y - 30, 650, BH + 60, "ANALYTICS STORE · PostgreSQL 16 · medallion")
bronze = comp(790, MAIN_Y, "Bronze", "PostgreSQL", logo="postgresql", fill=LAYER["bronze"])
silver = comp(1020, MAIN_Y, "Silver", "PostgreSQL", logo="postgresql", fill=LAYER["prata"])
gold = comp(1250, MAIN_Y, "Gold · star schema", "PostgreSQL", logo="postgresql", fill=LAYER["ouro"])


def step(left: dict, right: dict, label: str, dx: int = 0) -> None:
    arrow(
        [(left["r"], MY), (right["l"], MY)],
        label=label,
        at=((left["r"] + right["l"]) / 2 + dx, MY - 20),
    )


step(gen, raw, "1 JSON", dx=-14)
step(raw, proc, "2 consume", dx=-8)
step(proc, bronze, "3 JDBC", dx=-14)
step(bronze, silver, "4 dbt")
step(silver, gold, "5 dbt")

NY = 100
note(330, NY, 150, "3 partitions · 7-day retention", to=(raw["cx"], raw["t"]))
note(560, NY, 150, "Pydantic model · JDBC batches of 100", to=(proc["cx"], proc["t"]))
note(790, NY, 150, "raw JSONB events and fraud alerts", to=(bronze["cx"], bronze["t"] - 30))
note(
    1020,
    NY,
    150,
    "incremental models, one row per transaction",
    to=(silver["cx"], silver["t"] - 30),
)
note(1250, NY, 150, "2 dims · 2 facts · 2 aggregations", to=(gold["cx"], gold["t"] - 30))

# ------------------------------------------------------------------------------------------------ fraud branch
Y2 = 530
fraud = comp(560, Y2, "Fraud detection", "Flink 1.20", logo="flink")
alerts = comp(330, Y2, "fraud.alerts", "Kafka 3.8", logo="kafka")

arrow(
    [(520, MY), (520, Y2 + 35), (fraud["l"], Y2 + 35)],
    label="A same events",
    at=(510, 440),
    align="right",
)
arrow(
    [(fraud["l"], Y2 + 100), (alerts["r"], Y2 + 100)],
    label="B alerts",
    at=(530, Y2 + 108),
)
arrow(
    [(fraud["r"], Y2 + 35), (bronze["cx"], Y2 + 35), (bronze["cx"], bronze["b"])],
    label="C alerts (JDBC)",
    at=(bronze["cx"] + 10, 440),
    align="left",
)
note(
    760,
    Y2 + 65,
    190,
    "5 rules, state per customer in RocksDB · exactly-once checkpoints every 60 s",
    to=(fraud["r"], Y2 + 95),
    frm="left",
)

# ------------------------------------------------------------------------------------------------ orchestration
air = comp(
    1020,
    Y2,
    "Orchestration and transformation",
    "Airflow 2.10 + dbt",
    logo="airflow",
    logo2="dbt",
    w=380,
)
for layer, label in ((silver, "runs staging, hourly"), (gold, "runs marts, hourly")):
    arrow(
        [(layer["cx"], air["t"]), (layer["cx"], layer["b"])],
        color=SOFT,
        dashed=True,
        label=label,
        at=(layer["cx"] + 10, 440),
        align="left",
    )
note(
    1020,
    700,
    380,
    "4 DAGs · dbt tests every 15 min · daily retention and vacuum",
    to=(air["cx"], air["b"]),
)

# ------------------------------------------------------------------------------------------------ monitoring
obs = comp(
    1560, MAIN_Y, "Monitoring", "Prometheus + Grafana", logo="prometheus", logo2="grafana", w=170
)
arrow(
    [(1420, MY), (obs["l"], MY)],
    color=SOFT,
    dashed=True,
    label="metrics",
    at=((1420 + SEP2) / 2, MY - 20),
)
person(1860, MAIN_Y + 28)
T(1895, MAIN_Y + 118, "Dashboard user", size=13, align="center")
arrow([(obs["r"], MY), (1860, MY)], label="dashboards", at=(1780, MY - 20))
note(1560, NY, 170, "scrapes Kafka, Flink and PostgreSQL", to=(obs["cx"], obs["t"]))
note(1810, NY, 170, "4 dashboards · 14 alerts, 5 of them on SLOs", to=(1895, MAIN_Y + 28))

# ------------------------------------------------------------------------------------------------ delivery
argo = comp(1560, Y2, "GitOps", "Argo CD", letters="CD", w=170)
gh = comp(1820, Y2, "Repository and CI", "GitHub Actions", logo="github")
arrow([(gh["l"], gh["cy"]), (argo["r"], gh["cy"])], label="manifests", at=(1790, gh["cy"] - 20))
arrow(
    [
        (argo["l"], argo["cy"]),
        (1460, argo["cy"]),
        (1460, 765),
        (fraud["cx"], 765),
        (fraud["cx"], fraud["b"]),
    ],
    color=SOFT,
    dashed=True,
    label="syncs Kafka topics and Flink jobs",
    at=(fraud["cx"] + 10, 745),
    align="left",
)
note(
    1560,
    700,
    170,
    "auto-sync and self-heal · also network policies and alert rules",
    to=(argo["cx"], argo["b"]),
)
note(
    1810,
    700,
    170,
    "lint · types · tests · dependency audit · dbt · Docker · manifests",
    to=(gh["cx"], gh["b"]),
)

Y3 = 850
tf = comp(1560, Y3, "Provisioning", "Terraform + Terragrunt", logo="terraform", w=170)
note(
    1810,
    880,
    170,
    "6 modules: operators, database, Airflow, monitoring",
    to=(tf["r"], tf["cy"]),
    frm="left",
)

# ------------------------------------------------------------------------------------------------ planned
container(330, Y3 - 35, 1090, BH + 50, "NEXT · in the repository, not wired into the pipeline yet")
dlq = comp(350, Y3, "Dead letter queue", "Kafka", logo="kafka", dashed=True)
ml = comp(710, Y3, "ML anomaly score", "Isolation Forest", logo="python", dashed=True)
agg = comp(1070, Y3, "Real-time metrics", "Flink", logo="flink", dashed=True)
note(520, 890, 150, "topic, record format and contract tests", to=(dlq["r"], dlq["cy"]), frm="left")
note(880, 890, 150, "training script and scorer", to=(ml["r"], ml["cy"]), frm="left")
note(1240, 890, 150, "topic and job manifest", to=(agg["r"], agg["cy"]), frm="left")

T(
    SEP1 + 30,
    Y1 - 30,
    "1-5 = data path · A-C = fraud path · dashed gray = orchestration, metrics and sync · dashed box = not wired yet",
    size=11,
    color=SOFT,
)

# straight (elbow) arrows and lines, also in older Excalidraw renderers
for el in b.elements:
    if el["type"] in ("arrow", "line"):
        el["strokeSharpness"] = "sharp"
        el["roundness"] = None

save(OUT, source="streamflow-analytics")
