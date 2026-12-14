# StreamFlow Analytics

**Real-time Streaming Fraud Detection Platform for E-commerce**

Portfolio project on synthetic data: an event-driven architecture built with Apache Kafka, Apache Flink, Apache Airflow, and PostgreSQL on Kubernetes. It covers rule-based fraud detection with per-customer Flink state, dbt models run by Airflow, SLO alert rules, Terraform and ArgoCD GitOps. See [Status](#status) for what is wired and what is still missing.

[![CI](https://github.com/arthurmgraf/streamflow-analytics/actions/workflows/ci.yaml/badge.svg)](https://github.com/arthurmgraf/streamflow-analytics/actions)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![Coverage >80%](https://img.shields.io/badge/coverage-%3E80%25-brightgreen.svg)]()
[![Ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://docs.astral.sh/ruff/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue.svg)](https://mypy-lang.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## Why This Project Exists

The scenario is a fictional Brazilian e-commerce company with physical and online stores that needs to:

- **Detect fraud** in card transactions within seconds, not in a nightly batch
- **Keep analytics tables** refreshed every hour
- **Explain every alert** by the rules that triggered it
- **Run on $0 budget** using on-premise K3s

Transactions flow through Kafka, are processed by Flink with keyed state (KeyedProcessFunction + RocksDB), scored by 5 business rules, persisted in PostgreSQL using Medallion architecture, transformed by dbt under Airflow, and described as code with Terraform and ArgoCD.

---

## Key Facts

| Item | Value |
|------|-------|
| Data | Synthetic; event rate and fraud share are set in `config/` |
| Fraud Detection | 5 weighted rules, alert when score >= 0.7 |
| Checkpointing | EXACTLY_ONCE every 60 s with RocksDB |
| Tests | 277 passing in CI, 91% coverage (gate at 80%) |
| Deployment | Terraform modules + ArgoCD Application with auto-sync |
| SLO Targets | 99.5% availability, p99 processing < 5 s (targets, not measurements) |
| Infrastructure Cost | $0 (single-node K3s) |

---

## Status

| Part | State |
|------|-------|
| Event generator, fraud rules, per-customer state, event schemas | Written and tested |
| Flink pipelines (Kafka source, JDBC and Kafka sinks) | Written; the pipeline builders have no automated test yet |
| dbt models and Airflow DAGs | Written; dbt is parsed and the DAG files are tested in CI, without a database |
| Terraform modules, K8s manifests, ArgoCD Application | Written; Kafka, security and monitoring manifests are checked in CI |
| Flink job launcher | **Missing**: the job modules have no `__main__`, so the FlinkDeployments do not start a pipeline yet |
| Dead Letter Queue | Topic, record builder and contract tests exist; no job writes to it yet, malformed events are logged and skipped |
| ML score (Isolation Forest) | Training script, features and scorer exist; the fraud job does not call them yet |
| Real-time aggregator | Topic and manifest only, no job code yet |
| Blacklist (FR-005) | Rule exists; nothing loads the list in the Flink job yet |
| `streamflow_*` metrics | Names defined and used by alerts, SLOs and the fraud dashboard; the jobs do not export them yet |

There is no live environment at the moment.

---

## Architecture

![StreamFlow Analytics architecture: Kafka, Flink, PostgreSQL, Airflow and dbt on K3s](diagrams/architecture.png)

Solid boxes are the designed data path, implemented in this repository. Dashed boxes have code or manifests but are not wired into it yet (details in [Status](#status)). Editable source: [architecture.excalidraw](diagrams/architecture.excalidraw).

<details>
<summary>Text version</summary>

```
                                    ┌──────────────────────────────────────┐
                                    │        K3s CLUSTER (Single-Node)     │
                                    │    4 CPU | 9.7GB RAM | 598GB Disk   │
                                    │    Managed by: Terraform + Terragrunt│
┌─────────────────┐                 ├──────────────────────────────────────┤
│  Event Sources   │                │                                      │
│ ─────────────── │  Kafka Producer │  streamflow-kafka (Strimzi/KRaft)   │
│ Synthetic Gen   │ ──────────────▶ │  ┌──────────────────────────────┐   │
│ (POS, website,  │                 │  │ transactions.raw (3 partitions)│   │
│  mobile app)    │                 │  │ fraud.alerts                  │   │
│                 │                 │  │ metrics.realtime (planned)    │   │
│                 │                 │  │ streamflow.dlq (planned)      │   │
└─────────────────┘                 │  └──────────────┬───────────────┘   │
                                    │                 │                    │
                                    │  streamflow-processing (Flink K8s)  │
                                    │  ┌──────────────▼───────────────┐   │
                                    │  │ transaction-processor        │   │
                                    │  │   └─▶ Parse + Validate      │   │
                                    │  │   └─▶ DLQ (planned)         │   │
                                    │  │                              │   │
                                    │  │ fraud-detector (KeyedProcess)│   │
                                    │  │   └─▶ 5 Rules (ML planned) │   │
                                    │  │   └─▶ RocksDB State        │   │
                                    │  │   └─▶ EXACTLY_ONCE         │   │
                                    │  │                              │   │
                                    │  │ realtime-aggregator (planned)│   │
                                    │  │   └─▶ Windowed Metrics     │   │
                                    │  └──────────────┬───────────────┘   │
                                    │                 │                    │
                                    │  streamflow-data (CloudNativePG)    │
                                    │  ┌──────────────▼───────────────┐   │
                                    │  │ PostgreSQL 16                │   │
                                    │  │  bronze.* (raw events)      │   │
                                    │  │  silver.* (cleaned, deduped)│   │
                                    │  │  gold.*   (star schema)     │   │
                                    │  └──────────────┬───────────────┘   │
                                    │                 │                    │
                                    │  streamflow-orchestration (Airflow) │
                                    │  ┌──────────────▼───────────────┐   │
                                    │  │ dbt_staging    (@hourly)     │   │
                                    │  │ dbt_marts      (@hourly)     │   │
                                    │  │ dbt_quality    (*/15 min)    │   │
                                    │  │ maintenance    (@daily)      │   │
                                    │  └─────────────────────────────┘   │
                                    │                                      │
                                    │  streamflow-monitoring               │
                                    │  ┌─────────────────────────────┐    │
                                    │  │ Prometheus + Grafana         │    │
                                    │  │ 4 Dashboards | 9 Alert Rules│    │
                                    │  │ 5 SLO Definitions           │    │
                                    │  │ Error Budget Tracking        │    │
                                    │  └─────────────────────────────┘    │
                                    └──────────────────────────────────────┘
```

</details>

---

## Fraud Detection Engine

### Rules

The fraud detector uses a `KeyedProcessFunction` with fault-tolerant state backed by RocksDB. Each customer's state (running statistics, velocity window, last location) is checkpointed with EXACTLY_ONCE semantics.

**5 Business Rules:**

| Rule | ID | Logic | Weight |
|------|----|-------|--------|
| High Value | FR-001 | Amount > 3x customer average (after 5+ txns) | 0.30 |
| Velocity | FR-002 | > 5 transactions in 10-minute window | 0.25 |
| Geographic | FR-003 | Impossible travel (> 500km in < 1 hour, Haversine) | 0.20 |
| Time Anomaly | FR-004 | Unusual hour (z-score > 2.0 via Welford's algorithm) | 0.15 |
| Blacklist | FR-005 | Customer on fraud list (list loading not wired yet) | 0.10 |

**Final Score:** Weighted average of the rules that triggered. An alert is generated when `score >= 0.7`, sent to the `fraud.alerts` topic and to `bronze.raw_fraud_alerts`.

### ML Score (FR-006, not wired yet)

The training script, the feature extraction and the scorer are in the repository and tested. The Flink job does not call them yet.

| Component | Detail |
|-----------|--------|
| Algorithm | Isolation Forest (unsupervised anomaly detection) |
| Features | 6-dimensional vector: amount_zscore, velocity_count, time_deviation, geo_speed_kmh, is_blacklisted, amount_ratio |
| Training | Offline on synthetic data (10k transactions) |
| Planned integration | `score_final = alpha * ml_score + (1 - alpha) * rules_score` (alpha=0.3) |
| Score Range | Normalized to [0, 1] via decision_function mapping |

### State Management

```
CustomerFraudState (per customer_id, in RocksDB ValueState and ListState)
├── amount_stats: RunningStats  (Welford's online algorithm, O(1) memory)
├── hour_stats: RunningStats    (transaction hour distribution)
├── last_location: GeoLocation  (lat, lon, timestamp)
├── velocity_window: list[float] (10-min sliding window timestamps)
├── is_blacklisted: bool
└── Serialization: JSON via to_bytes()/from_bytes()
    └── Contract tests ensure checkpoint compatibility
```

---

## Dead Letter Queue (not wired yet)

Today `transaction-processor` logs malformed events and skips them. The `streamflow.dlq` topic, the record builder (`common/dlq.py`) and its contract tests are ready. This is the target flow:

```
transactions.raw ──▶ transaction-processor
                         │
                         ├── Valid ──▶ Bronze tables
                         │
                         └── Invalid ──▶ streamflow.dlq topic
                                          │
                                          ├── original_event (truncated to 10KB)
                                          ├── error_type + error_message
                                          ├── source_topic + timestamp
                                          └── schema_version (forward-compatible)
```

`common/serialization.py` adds version-aware parsing: an unknown schema version triggers a warning and a best-effort parse. It is tested but not used by the jobs yet.

---

## Data Model: Medallion Architecture

```
┌──────────────────┐      ┌───────────────────┐      ┌──────────────────┐
│   BRONZE LAYER   │      │   SILVER LAYER    │      │    GOLD LAYER    │
│   (Raw Events)   │      │   (Cleaned)       │      │  (Star Schema)   │
│ ──────────────── │      │ ───────────────── │      │ ──────────────── │
│ raw_transactions │ ───▶ │ stg_transactions  │ ───▶ │ fct_transactions │
│ raw_fraud_alerts │      │ stg_fraud_alerts  │      │ fct_fraud_alerts │
│                  │      │ int_customer_stats│      │ dim_customer     │
│                  │      │                   │      │ dim_store        │
│                  │      │                   │      │ agg_hourly_sales │
│                  │      │                   │      │ agg_daily_fraud  │
└──────────────────┘      └───────────────────┘      └──────────────────┘
   Flink JDBC sink           dbt, @hourly               dbt, @hourly
   (streaming)               (staging incremental)      (star schema)
```

All layers coexist as PostgreSQL schemas (not separate databases): single connection, no cross-DB foreign data wrappers needed.

---

## Technology Stack

| Category | Technology | Purpose |
|----------|-----------|---------|
| **Streaming** | Apache Kafka (Strimzi, KRaft) | Event backbone, no ZooKeeper |
| **Processing** | Apache Flink (PyFlink, K8s Operator) | KeyedProcessFunction, RocksDB state, EXACTLY_ONCE |
| **ML** | scikit-learn (Isolation Forest) | Unsupervised anomaly detection, trained offline (not wired into Flink yet) |
| **Orchestration** | Apache Airflow (LocalExecutor) | Cosmos DbtTaskGroup DAGs, SLA, callbacks |
| **Transforms** | dbt-core + dbt-postgres (Cosmos) | Medallion transforms with lineage and testing |
| **Database** | PostgreSQL 16 (CloudNativePG) | Medallion architecture (Bronze/Silver/Gold) |
| **Infrastructure** | K3s + Terraform + Terragrunt | Operator-native Kubernetes, IaC |
| **Deployment** | ArgoCD | GitOps with auto-sync, self-heal, prune |
| **Monitoring** | Prometheus + Grafana | 4 dashboards, 9 alert rules, 5 SLO alerts |
| **Security** | NetworkPolicies + PDBs | Namespace isolation, non-root pods |
| **CI/CD** | GitHub Actions | 7 jobs: lint, typecheck, test matrix, security, dbt, docker, K8s |
| **Quality** | ruff + mypy --strict + pytest | Lint, strict typing and 277 passing tests in CI |

---

## Architecture Decisions (ADRs)

| # | Decision | Choice | Rationale |
|---|----------|--------|-----------|
| 001 | Kafka Metadata | KRaft (no ZooKeeper) | Saves ~512MB RAM, ZK deprecated in Kafka 4.0+ |
| 002 | Airflow Executor | LocalExecutor | KubernetesExecutor too resource-hungry for single-node |
| 003 | PostgreSQL HA | Single instance | No replica needed for portfolio project |
| 004 | Medallion Layers | Schemas (not databases) | Single connection, no cross-DB FDW needed |
| 005 | Infrastructure | Terraform + Terragrunt | State management, declarative, code-reviewable |
| 006 | Code Structure | Python monorepo | Shared Pydantic models, single test suite |
| 007 | Terraform State | Local backend | Single developer, $0 cost |
| 008 | Fraud State | KeyedProcessFunction + RocksDB | Fault-tolerant, survives restarts, EXACTLY_ONCE |
| 009 | ML Integration | Offline training, online scoring | Isolation Forest to be loaded in Flink open() and scored per event (not wired yet) |
| 010 | Error Handling | Dead Letter Queue | Never lose data, investigate failures later (not wired yet) |
| 011 | Deployment | ArgoCD GitOps | Auto-sync, self-heal, declarative, audit trail |
| 012 | Monitoring | SLO-based with error budgets | 99.5% availability, p99 latency < 5s |
| 013 | Data Transforms | dbt over raw SQL | Lineage, schema tests, incremental models |
| 014 | dbt + Airflow | Astronomer Cosmos DbtTaskGroup | Per-model tasks, auto-dependency mapping |
| 015 | Flink Docker | PyFlink without custom JAR | Zero Java toolchain, PythonDriver JAR |

Full ADR documentation: [ARCHITECTURE.md](ARCHITECTURE.md) | Detailed ADRs: [docs/adr/](docs/adr/)

---

## Repository Structure

```
streamflow-analytics/
├── src/
│   ├── models/                          # Pydantic v2 data models
│   │   ├── transaction.py               #   Transaction event schema
│   │   ├── customer.py                  #   Customer profile
│   │   ├── store.py                     #   Store reference
│   │   └── fraud_alert.py               #   Alert with FR-001..FR-006
│   ├── flink_jobs/                      # PyFlink streaming jobs
│   │   ├── transaction_processor.py     #   Kafka -> validate -> Bronze
│   │   ├── fraud_detector.py            #   FraudRuleEvaluator (5 rules, pure Python)
│   │   ├── fraud_detector_function.py   #   KeyedProcessFunction (Flink state)
│   │   ├── fraud_pipeline.py            #   Pipeline builder (source -> keyed -> sinks)
│   │   ├── common/
│   │   │   ├── state.py                 #   CustomerFraudState, RunningStats, GeoLocation
│   │   │   ├── serialization.py         #   Schema-versioned JSON serialization
│   │   │   ├── dlq.py                   #   Dead Letter Queue record builder (not wired yet)
│   │   │   └── schemas.py              #   Flink SQL schema definitions
│   │   └── ml/
│   │       ├── feature_engineering.py   #   6-feature vector extraction
│   │       └── model_scorer.py          #   Isolation Forest scorer [0,1] (not wired yet)
│   ├── dags/                            # Airflow DAGs (Cosmos DbtTaskGroup)
│   │   ├── dbt_staging.py              #   Bronze -> Silver via Cosmos
│   │   ├── dbt_marts.py                #   Silver -> Gold via Cosmos
│   │   ├── dbt_quality.py              #   Singular dbt tests
│   │   ├── maintenance.py               #   Prune + VACUUM with notifications
│   │   └── common/callbacks.py          #   Shared failure/success/SLA callbacks
│   ├── generators/                      # Synthetic data generation
│   │   ├── transaction_generator.py     #   Realistic Brazilian transactions
│   │   ├── customer_generator.py        #   Customer profiles with risk levels
│   │   ├── store_generator.py           #   10 Brazilian cities
│   │   ├── fraud_patterns.py            #   Fraud injection (4 patterns)
│   │   └── kafka_producer.py            #   Confluent Kafka wrapper
│   └── utils/
│       ├── config.py                    #   YAML config loader with merge
│       ├── logging.py                   #   Structured JSON logging
│       ├── db.py                        #   PostgreSQL connection helper
│       └── metrics.py                   #   Business metrics collector
│
├── tests/
│   ├── unit/                            # 14 test files, 208 tests
│   │   ├── test_models.py               #   Pydantic model validation
│   │   ├── test_fraud_detector.py       #   FraudRuleEvaluator rules
│   │   ├── test_fraud_rule_evaluator.py #   Renamed evaluator tests
│   │   ├── test_fraud_detector_function.py  # KeyedProcessFunction mocks
│   │   ├── test_feature_engineering.py  #   Feature vector extraction
│   │   ├── test_model_scorer.py         #   ML scorer range [0,1]
│   │   ├── test_dlq.py                  #   DLQ record structure
│   │   ├── test_serialization.py        #   Schema-versioned parsing
│   │   ├── test_state_serialization.py  #   to_bytes()/from_bytes()
│   │   ├── test_generators.py           #   Transaction/fraud generation
│   │   ├── test_config.py               #   Config loading + merge
│   │   └── test_metrics.py              #   MetricsCollector
│   ├── integration/                     # Cross-module integration
│   │   ├── test_full_pipeline.py        #   Generator -> Fraud Engine flow
│   │   └── test_ml_pipeline.py          #   State -> Features -> ML Score
│   ├── contract/                        # Schema compatibility contracts
│   │   ├── test_transaction_schema.py   #   Transaction producer/consumer
│   │   ├── test_fraud_alert_schema.py   #   Alert schema guarantee
│   │   ├── test_dlq_schema.py           #   DLQ record structure
│   │   └── test_state_compat.py         #   State serialization roundtrip
│   └── conftest.py                      #   Shared fixtures (state, ML, transactions)
│
├── sql/
│   ├── migrations/                      #   001-004: Bronze, Silver, Gold, Indexes
│   ├── transforms/
│   │   ├── bronze_to_silver.sql         #   Incremental dedup transform
│   │   ├── silver_to_gold.sql           #   Star schema build
│   │   ├── update_customer_stats.sql
│   │   └── gold/                        #   Per-dimension/fact SQL (7 files)
│   └── quality/                         #   Per-check SQL (4 files)
│
├── infra/
│   ├── modules/                         #   6 Terraform modules
│   │   ├── namespaces/                  #   K8s namespace creation
│   │   ├── strimzi-kafka/               #   Strimzi + Kafka CRD
│   │   ├── flink-operator/              #   Flink K8s Operator
│   │   ├── cloudnativepg/               #   CNPG + PostgreSQL CRD
│   │   ├── airflow/                     #   Airflow Helm release
│   │   └── monitoring/                  #   kube-prometheus-stack
│   └── environments/dev/                #   Terragrunt DRY configs
│
├── k8s/
│   ├── kafka/kafka-topics.yaml          #   4 KafkaTopics (incl. DLQ)
│   ├── flink/                           #   3 FlinkDeployments (aggregator has no job code yet)
│   │   ├── fraud-detector.yaml          #     RocksDB, EXACTLY_ONCE, savepoint
│   │   ├── transaction-processor.yaml   #     Security context, Prometheus
│   │   └── realtime-aggregator.yaml     #     Non-root, capabilities dropped
│   ├── security/
│   │   ├── network-policies.yaml        #   5 NetworkPolicies (namespace isolation)
│   │   └── pod-disruption-budgets.yaml  #   3 PDBs (Kafka, PG, Flink)
│   ├── monitoring/
│   │   ├── service-monitors.yaml        #   Prometheus ServiceMonitors
│   │   ├── alerting-rules.yaml          #   9 PrometheusRules
│   │   └── slo-rules.yaml              #   5 SLO definitions + error budgets
│   ├── argocd/application.yaml          #   GitOps Application (auto-sync, self-heal)
│   └── kustomization.yaml              #   Kustomize base for all resources
│
├── scripts/
│   ├── deploy.sh                        #   Deploy (ArgoCD/kubectl) + smoke tests
│   ├── setup.sh                         #   Cluster bootstrap
│   ├── generate_events.py               #   CLI event generator
│   ├── seed_data.py                     #   Seed Silver reference data
│   ├── run_migrations.py                #   SQL migration runner
│   ├── verify_pipeline.py               #   E2E health check
│   └── train_model.py                   #   Offline ML model training
│
├── dbt/                                 #   dbt project (Cosmos integration)
│   ├── models/staging/                  #     Bronze -> Silver transforms
│   ├── models/intermediate/             #     Customer aggregations
│   ├── models/marts/                    #     Gold star schema (dims + facts)
│   └── macros/                          #     generate_schema_name (routes to PG schemas)
│
├── docker/                              #   Container images (3 Dockerfiles)
│   ├── flink/Dockerfile                 #     PyFlink + scikit-learn
│   ├── airflow/Dockerfile               #     Airflow + Cosmos + dbt
│   └── generator/Dockerfile             #     Synthetic event generator
│
├── config/                              #   YAML configurations
├── docs/                                #   ARCHITECTURE, FRAUD_DETECTION, RUNBOOK, ADRs
├── .github/workflows/
│   ├── ci.yaml                          #   7 jobs: lint, type, test, security, dbt, docker, K8s
│   └── deploy.yaml                      #   ArgoCD/kubectl deploy + smoke tests
├── pyproject.toml                       #   ruff, mypy, pytest config
└── Makefile                             #   Dev commands (15 targets)
```

---

## Getting Started

### Prerequisites

- K3s cluster (or any Kubernetes 1.28+)
- Python 3.11+
- Terraform 1.7+ and Terragrunt
- kubectl configured for your cluster

### Quick Setup

Steps 1, 6 and `generate_events.py --dry-run` work without a cluster. Step 3 applies the manifests, but the Flink jobs need the launcher listed in [Status](#status) before data reaches PostgreSQL.

```bash
# 1. Clone and install
git clone https://github.com/arthurmgraf/streamflow-analytics.git
cd streamflow-analytics
pip install -e ".[dev]"

# 2. Deploy infrastructure (5 namespaces + all operators)
bash scripts/setup.sh

# 3. Deploy application (security + Kafka + Flink + monitoring)
make deploy

# 4. Run database migrations
python scripts/run_migrations.py --env dev

# 5. Seed reference data
python scripts/seed_data.py --env dev

# 6. Train ML model (optional, generates models/fraud_model.joblib)
python scripts/train_model.py

# 7. Start generating events
python scripts/generate_events.py --events-per-second 100 --duration 600

# 8. Verify everything
python scripts/verify_pipeline.py
```

### Alternative: ArgoCD GitOps Deploy

```bash
# One command: ArgoCD handles everything via Git sync
make deploy-argocd

# ArgoCD will auto-sync on every git push to main
# Self-heal if someone manually changes resources
# Prune resources removed from Git
```

### Access UIs

```bash
# Grafana (4 dashboards + SLO tracking)
kubectl port-forward -n streamflow-monitoring svc/kube-prometheus-stack-grafana 3000:80

# Airflow (4 DAGs: 3 Cosmos DbtTaskGroup + 1 maintenance)
kubectl port-forward -n streamflow-orchestration svc/airflow-webserver 8080:8080

# Flink (job dashboard + checkpoints)
kubectl port-forward -n streamflow-processing svc/flink-jobmanager 8081:8081

# ArgoCD (GitOps dashboard)
kubectl port-forward svc/argocd-server -n argocd 8443:443
```

---

## Testing

```bash
# Full test suite (279 tests: 277 run, 2 skipped)
make test

# By category
make test-unit          # Unit tests (208 tests)
make test-contract      # Schema contract tests (56 tests)
make test-integration   # Cross-module integration (15 tests)

# With coverage
make test-cov           # Fails if < 80% coverage

# Quality gates
make lint               # ruff (strict: E, F, I, UP, B, SIM, N, RUF)
make typecheck          # mypy --strict (zero errors)
make check              # lint + typecheck + test (all in one)
```

### Test Categories

| Category | Tests | Purpose |
|----------|-------|---------|
| **Unit** | 208 | Individual function/class behavior + chaos + dbt DAGs |
| **Contract** | 56 | Schema compatibility between producers/consumers |
| **Integration** | 15 | Cross-module flows (Generator -> Engine -> Alert) |
| **Chaos** | 38 of the unit tests | State corruption, extreme inputs, ML degradation |

**Contract tests** guarantee that schema changes don't break downstream consumers. They validate:
- Required fields and validation rules
- Serialization format compatibility
- State checkpoint roundtrip safety (to_bytes/from_bytes)
- Forward compatibility for schema evolution

---

## Monitoring & Observability

### Grafana Dashboards

| Dashboard | Key Metrics |
|-----------|-------------|
| **Pipeline Overview** | Total events, throughput, latency, error rate |
| **Kafka Metrics** | Consumer lag, messages in/out, partition health |
| **Flink Processing** | Records/sec, checkpoint duration, backpressure |
| **Fraud Monitoring** | Alert count, fraud rate, rule breakdown, ML scores |

The fraud dashboard, the two business alerts and the SLOs read `streamflow_*` metrics, which the jobs do not export yet.

### Alert Rules (9)

| Alert | Condition | Severity |
|-------|-----------|----------|
| KafkaConsumerLagHigh | Lag > 10,000 events for 5 min | Warning |
| KafkaBrokerDown | Broker down for 2 min | Critical |
| FlinkJobFailed | Job uptime = 0 for 5 min | Critical |
| FlinkCheckpointFailing | Checkpoint duration unchanged in 10 min, for 15 min | Warning |
| FlinkJobRestartsTooHigh | > 3 restarts in 1 hour | Warning |
| PostgreSQLDown | Database down for 2 min | Critical |
| PostgreSQLDiskUsageHigh | Database size > 8 GB | Warning |
| FraudRateSpike | > 10% fraud rate over 5 min | Warning |
| NoTransactionsProcessed | No transactions in 15 min | Warning |

### SLO Definitions (5)

| SLO alert | Fires when | For |
|-----|--------|--------|
| Availability | Success rate < 99.5% | 10 min |
| Latency (p99) | > 5 seconds | 10 min |
| Data Freshness | No data processed for 5 minutes | 5 min |
| Error Budget | < 25% of the 30-day budget left | 1 hour |
| Fraud Detection (p95) | > 2 seconds | 10 min |

---

## Batch Pipeline (Airflow + dbt via Cosmos)

| DAG | Schedule | Engine | Features |
|-----|----------|--------|----------|
| `dbt_staging` | `@hourly` | Cosmos DbtTaskGroup | Bronze -> Silver, per-model tasks, SLA |
| `dbt_marts` | `@hourly` | Cosmos DbtTaskGroup | Silver -> Gold, ExternalTaskSensor waits for staging |
| `dbt_quality` | `*/15 min` | Cosmos DbtTaskGroup | Singular dbt tests (freshness, positive amounts) |
| `maintenance` | `Daily 03:00` | PostgresOperator | Parallel prune + VACUUM ANALYZE |

All dbt DAGs use Astronomer Cosmos `DbtTaskGroup` with `InvocationMode.SUBPROCESS`, so each dbt model runs as a separate Airflow task with per-model retries, lineage, and callbacks.

---

## Kubernetes Security

| Control | Implementation |
|---------|---------------|
| **Pod Security** | runAsNonRoot, runAsUser: 9999, capabilities: drop ALL |
| **Network Isolation** | 5 NetworkPolicies (default-deny + allow-lists) |
| **Disruption Budget** | PDBs for Kafka, PostgreSQL, Flink JobManager |
| **GitOps** | ArgoCD auto-sync with self-heal (drift protection) |
| **CI Security** | pip-audit dependency scanning, kubeval manifest validation |

---

## CI/CD Pipeline (7 Jobs)

```
Push to main/PR
    │
    ├── Lint & Format (ruff check + format)
    ├── Type Check (mypy --strict)
    ├── Security Scan (pip-audit via requirements.txt)
    ├── K8s Validate (kubeval --strict)
    ├── dbt Validate (dbt parse: syntax only, no DB)
    └── Docker Build (PyFlink + Generator + Airflow-dbt images)
            │
            ▼ (after lint + typecheck pass)
    Test Matrix (Python 3.11 + 3.12)
        ├── Unit Tests
        ├── Contract Tests
        ├── Integration Tests
        └── Coverage Report (>80%, Python 3.12 only)
            │
            ▼ (manual trigger)
    Deploy
        ├── Pre-deploy (contract tests + kubeval)
        ├── Deploy (ArgoCD sync OR kubectl apply)
        └── Post-deploy Smoke Tests
```

---

## Documentation

| Document | Description |
|----------|-------------|
| [ARCHITECTURE.md](ARCHITECTURE.md) | ADRs, component details, data flow |
| [ROADMAP.md](ROADMAP.md) | Staff-level upgrade plan and phases |
| [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md) | Step-by-step setup guide |
| [docs/FRAUD_DETECTION.md](docs/FRAUD_DETECTION.md) | Fraud rules, ML integration, tuning |
| [docs/RUNBOOK.md](docs/RUNBOOK.md) | Operations runbook and alert response |

---

## Author

**Arthur Maia Graf**

Lead Data Engineer

---

## License

MIT License - see [LICENSE](LICENSE) for details.
