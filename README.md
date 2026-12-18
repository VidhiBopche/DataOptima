# DataOptima
### Intelligent AWS Cost Optimization Platform

An end-to-end academic data engineering and FinOps platform for identifying AWS S3 storage and Glue ETL cost-saving opportunities through batch analytics, streaming and dependency-aware recommendations.

## Problem statement
Growing cloud data volumes increase storage and processing expenses. DataOptima analyzes these expenses while considering retention policies, business dependencies and operational risks. It recommends changes rather than automatically applying them.

## Features
- AWS S3 metadata, storage and request cost analysis using AWS Pricing API rates.
- SHA-256 duplicate detection and dependency-aware SafeSavings recommendations.
- CSV, GZIP and Parquet comparison, lifecycle recommendations, net savings and payback estimation.
- Glue ETL cost optimization using simulated workload histories.
- Cost forecasting, statistical analysis and rule-based anomaly monitoring.
- Kafka and PySpark Structured Streaming with MySQL persistence.
- Actual AWS S3 inventory, sampled Glue metadata, CloudWatch daily metrics and opt-in Cost Explorer service-wise billing.
- Airflow batch orchestration, interactive savings calculator and 12-page Streamlit dashboard.

## Technology stack
| Category | Technologies |
|---|---|
| Programming | Python 3.11, SQL |
| Processing | Apache Spark / PySpark 3.5.3, Pandas, NumPy, PyArrow |
| Streaming | Apache Kafka 3.9.1 |
| Orchestration | Apache Airflow 2.10.5 |
| Cloud | AWS S3, Glue, Pricing API, CloudWatch, Cost Explorer, boto3 |
| Database | MySQL |
| Visualization | Streamlit, Plotly |
| Environment | Windows, Java 17, Ubuntu WSL |

## Architecture
```mermaid
flowchart TD
    A[AWS S3 and Glue] --> B[Batch collectors]
    P[AWS Pricing API] --> B
    B --> C[MySQL metadata]
    C --> D[Optimization engines]
    E[Airflow manual DAG] --> R[Windows host runner]
    R --> B
    R --> D
    D --> J[CSV analytical reports]
    F[Simulated usage generator] --> G[Kafka usage topic]
    A --> Q[Actual AWS collector]
    W[CloudWatch and Cost Explorer] --> Q
    Q --> T[Kafka actual topic]
    Q --> N[Local JSON snapshot]
    G --> H[PySpark simulated consumer]
    T --> U[PySpark actual consumer]
    H --> I[MySQL simulated usage]
    U --> V[MySQL actual observations]
    I --> K[Streamlit dashboard]
    V --> K
    N --> K
    J --> K
```

## Project results
| Metric | Demonstration result |
|---|---:|
| Format benchmark dataset | 10,000 records |
| GZIP size reduction | 72.26% |
| Parquet size reduction | 50.46% |
| Potential Glue monthly savings | $380.13 |
| Potential Glue annual savings | $4,561.52 |
| Estimated Glue cost reduction | 46.53% |
| S3 non-marker objects | 7 |
| SafeSavings candidates blocked | 3 of 3 |
| Simulated streaming records in MySQL | 466 |
| Actual AWS observations in MySQL | 58 |
| Latest billing categories | 12 |
| Dashboard pages loaded | 12 of 12 |

Format reductions are measured on a sample dataset. Glue savings are hypothetical, not realized savings. Simulated streaming costs are not AWS bills. Actual billing is delayed, account-wide and may include negative adjustments. Counts are snapshots from local testing in December 2026, not guarantees of future results.

## Repository structure
```text
DataOptima/
  airflow/                 DAG and optional Docker configuration
  kafka/                   Optional Docker configuration
  scripts/host_runner.py   Local Airflow-to-Windows bridge
  sql/                     schema.sql, streaming.sql, actual_aws.sql
  src/
    collectors/            AWS observations and pricing
    optimization/          Cost and safety engines
    streaming/             Kafka producers and Spark consumers
    dashboard/             Streamlit application
    utils/                 Shared helpers
  tests/
  .env.example
  requirements.txt
  requirements-streaming.txt
  README_INTEGRATION.md
```

## Getting started
1. Install Python 3.11, MySQL, Java 17, Kafka and AWS CLI v2. For Airflow use a separate Linux/WSL environment.
2. Create and activate a Python virtual environment; install `requirements.txt` and `requirements-streaming.txt` with pip.
3. Create the `dataoptima` database. Review and import `sql/schema.sql`, `sql/streaming.sql` and `sql/actual_aws.sql` as a database administrator. Configure a least-privilege application user.
4. Copy `.env.example` to `.env`, configure your AWS profile, bucket, region and database connection. Never commit credentials.
5. Prepare the required pricing, policy/dependency metadata and analytical reports using the collectors and optimization modules. Generated data is excluded from Git. Schema import alone does not populate demo policies or reports.
6. Follow [integration instructions](README_INTEGRATION.md) for Kafka, actual monitoring and Airflow.

Run the dashboard from the project root:
```bash
python -m streamlit run src/dashboard/app.py --server.port 8502
```

## Safety and limitations
- No automatic S3 deletion or Glue configuration changes. Recommendations require review and workload validation.
- SafeSavings checks configured dependency and retention metadata; it is not a complete legal-hold, object-version or production deletion safety system.
- Actual AWS collection is bounded and read-only; API requests can incur charges. Cost Explorer is opt-in and one-shot.
- Glue job sampling is limited; optimization uses synthetic histories, not measured production workload improvements.
- Format performance depends on workload and dataset size. Compression savings are not universal.
- Local single-broker Kafka, SQLite Airflow and plaintext local connections are development-only. Docker deployment and automatic Airflow scheduling were not validated.
- The dashboard was page-load tested; not all downloads, edge cases or calculations were independently audited.

## Future scope
Multi-account monitoring, automated dependency discovery, production-grade orchestration, richer workload benchmarks, cloud-native streaming and improved forecasting.

## Author
**Vidhi Bopche**  
CDAC | PGCP - Big Data Analytics  
Individual Academic Project
