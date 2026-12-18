# DataOptima integration guide

The verified local setup uses native Kafka on Windows, Spark 3.5.3, MySQL and Airflow 2.10.5 in Ubuntu WSL. Docker configuration files are retained as alternatives, not verified deployment instructions. Commands below assume an existing configured project and database; they do not provision AWS resources or seed all demo data.

## Windows preparation
From the project root in PowerShell:
```powershell
py -3.11 -m venv .venv311
.\.venv311\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -r requirements-streaming.txt
```
Create the environment only if it does not already exist. Configure Java 17 and the local Spark/Hadoop Windows prerequisites. Copy `.env.example` to `.env` and configure your own values. Import the three SQL schema files as administrator and grant the application user required table-level access. Do not share credentials.

## Native Kafka
Install Kafka 3.9.1 and configure a local single-node KRaft broker. Use a dedicated configuration and log directory, loopback listeners, broker port 9092, controller port 9093 and replication factor 1. Initialize storage only for a new broker; never reformat existing storage as a restart step. In the Kafka installation directory, start the configured broker (the demonstrated configuration was `config/dataoptima.properties`):
```powershell
$env:KAFKA_HEAP_OPTS="-Xms256m -Xmx512m"
.\bin\windows\kafka-server-start.bat config\dataoptima.properties
```
In a separate terminal verify connectivity and create topics if missing:
```powershell
Test-NetConnection 127.0.0.1 -Port 9092
.\bin\windows\kafka-topics.bat --bootstrap-server localhost:9092 --create --if-not-exists --topic dataoptima-usage --partitions 1 --replication-factor 1
.\bin\windows\kafka-topics.bat --bootstrap-server localhost:9092 --create --if-not-exists --topic dataoptima-actual --partitions 1 --replication-factor 1
```
Native Windows Kafka can encounter filesystem locking or checkpoint permission issues. Inspect logs before attempting recovery; do not delete or reset broker data blindly.

## Simulated streaming
In separate activated project-root terminals:
```powershell
python -m src.streaming.consumer
```
```powershell
python -m src.streaming.producer
```
The generator emits synthetic GET, PUT and Glue usage. Spark processes microbatches, calculates illustrative costs and threshold alerts, and writes idempotent event-ID records to MySQL. Checkpoints persist under `data/`. Stop with Ctrl+C. The first Spark run may download Maven connector dependencies.

## Actual AWS monitoring
Stop simulated streaming if RAM is limited. Start the actual consumer in an activated project-root terminal:
```powershell
python -m src.streaming.actual_consumer
```
In another activated terminal collect a single snapshot:
```powershell
python -m src.collectors.actual_aws --kafka
```
Optional recurring resource polling (minimum interval 300 seconds):
```powershell
python -m src.collectors.actual_aws --kafka --interval 300
```
Stop recurring collection with Ctrl+C. Optional one-shot CloudWatch and billing commands:
```powershell
python -m src.collectors.actual_aws --cloudwatch --kafka
python -m src.collectors.actual_aws --billing --kafka
```
Run optional commands only when needed: AWS API calls can incur charges, including Cost Explorer pagination. Billing is not a real-time event stream. It uses estimated unblended account-wide costs and groups by service. Never sum repeated snapshots. The grouped total is derived from the service rows, not an independent billing API reconciliation. The direct JSON path holds only the latest collection; MySQL preserves history. CloudWatch storage is StandardStorage and daily metrics can lag; object counts may differ from direct inventory because of folder markers and metric timing.

## Dashboard
```powershell
python -m streamlit run src/dashboard/app.py --server.port 8502
```
Open http://localhost:8502. Choose Live Cost Monitoring for simulated usage or Actual AWS Monitoring for actual observations. The latter supports direct JSON and Kafka/Spark/MySQL paths. Monitoring panels refresh every ten seconds; this does not trigger a fresh AWS API request. Existing batch reports are required for optimization pages.

## Airflow batch orchestration
Use Ubuntu WSL with a separate Python environment containing Airflow 2.10.5 installed with matching official constraints. The demonstrated environment was `~/dataoptima-airflow/.venv`. Adjust the Windows mount path below for your checkout.
```bash
cd ~/dataoptima-airflow
source .venv/bin/activate
export AIRFLOW_HOME="$HOME/dataoptima-airflow/airflow_home"
export AIRFLOW__CORE__EXECUTOR=SequentialExecutor
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__PARALLELISM=1
export AIRFLOW__WEBSERVER__WORKERS=1
export AIRFLOW__SCHEDULER__PARSING_PROCESSES=1
export AIRFLOW__WEBSERVER__WEB_SERVER_HOST=127.0.0.1
export DATAOPTIMA_BRIDGE="/mnt/c/Users/YOUR_USER/DataOptima/airflow/bridge"
unset DATAOPTIMA_BATCH_SCHEDULE
mkdir -p "$AIRFLOW_HOME/dags" "$DATAOPTIMA_BRIDGE"
cp "$DATAOPTIMA_BRIDGE/../dags/dataoptima_batch.py" "$AIRFLOW_HOME/dags/"
airflow db migrate
airflow standalone
```
In an activated Windows project-root terminal:
```powershell
python scripts/host_runner.py
```
Open http://localhost:8080, sign in locally, unpause and manually trigger `dataoptima_batch`. Only one host runner should operate. The DAG executes S3, Glue, forecast and recommendation stages in order. It uses cached pricing and format reports and refreshes simulated workloads and analytical reports. It does not automatically run Cost Explorer. Inspect bridge logs if a task fails; review stale requests before retrying. Keep the bridge private because it is a local task-control channel.

Automatic scheduling is configurable through `DATAOPTIMA_BATCH_SCHEDULE` but intentionally disabled and not tested. Airflow, the host runner and the laptop must be running for scheduled execution. Local SQLite and SequentialExecutor are not production deployment choices.

## Verification and security
- Syntax check: `python -m compileall -q src scripts airflow/dags tests`.
- Check MySQL record counts, simulated cost formula consistency and latest billing batch totals.
- Inspect SafeSavings decisions and recommendation approval flags.
- Verify all 12 dashboard pages and test downloads before a demonstration.
- Keep `.env`, generated data, logs, bridge requests, virtual environments and private keys outside Git.
- Use read-only AWS permissions appropriate to the enabled collectors. No automatic deletion or Glue modifications are required.

The local demonstration verified Kafka/Spark/MySQL integration, actual billing collection, manual Airflow execution and dashboard page loading. Full fresh-install reproduction, production security, Docker deployment and automatic scheduling remain unverified.
