from datetime import datetime, timedelta
from pathlib import Path
import os
import json, time, uuid
from airflow import DAG
from airflow.operators.python import PythonOperator
BRIDGE=Path(os.getenv('DATAOPTIMA_BRIDGE', '/opt/airflow/bridge'))

def run_host(stage):
    token=uuid.uuid4().hex
    request=BRIDGE/(token+'.request.json')
    temp=request.with_suffix('.tmp')
    temp.write_text(json.dumps({'stage':stage}))
    temp.replace(request)
    result=BRIDGE/(token+'.result.json')
    deadline=time.monotonic()+1800
    while time.monotonic()<deadline:
        if result.exists():
            info=json.loads(result.read_text()); print(info)
            if info['returncode']!=0: raise RuntimeError('Host stage failed; inspect host log '+token)
            return
        time.sleep(3)
    raise TimeoutError('Host runner unavailable or stage timed out; inspect host before retrying')

with DAG('dataoptima_batch',start_date=datetime(2026,1,1),schedule=os.getenv("DATAOPTIMA_BATCH_SCHEDULE") or None,catchup=False,max_active_runs=1,default_args={'retries':0,'execution_timeout':timedelta(minutes=32)},tags=['dataoptima','read-only']) as dag:
    tasks=[PythonOperator(task_id=s,python_callable=run_host,op_args=[s]) for s in ['s3','glue','forecast','recommendations']]
    for a,b in zip(tasks,tasks[1:]): a >> b


