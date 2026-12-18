import json, time, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BRIDGE=ROOT/'airflow'/'bridge'; BRIDGE.mkdir(parents=True,exist_ok=True)
STAGES={
's3':['collectors.s3_collector','optimization.cost_calculator','generate_request_usage','optimization.combined_cost_calculator','optimization.duplicate_detector','optimization.duplicate_savings_calculator','optimization.safe_savings_engine','optimization.lifecycle_optimizer','optimization.lifecycle_scenario_test','optimization.net_savings_calculator'],
'glue':['generate_glue_workloads','optimization.glue_cost_calculator','optimization.glue_optimizer'],
'forecast':['generate_cost_history','optimization.cost_forecasting_engine'],
'recommendations':['optimization.integrated_savings_engine','optimization.recommendation_engine']}
print('Host runner ready; only one instance should run.',flush=True)
while True:
    for req in sorted(BRIDGE.glob('*.request.json')):
        token=req.name.split('.')[0]; claimed=BRIDGE/(token+'.running.json')
        try: req.rename(claimed)
        except FileNotFoundError: continue
        code=1
        with (BRIDGE/(token+'.log')).open('w',encoding='utf-8') as log:
            try:
                stage=json.loads(claimed.read_text())['stage']
                for module in STAGES[stage]:
                    print(module,flush=True); log.write(module+'\n'); log.flush()
                    code=subprocess.run([sys.executable,'-m','src.'+module],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=600).returncode
                    if code: break
            except Exception as e: log.write(str(e)); code=1
        tmp=BRIDGE/(token+'.tmp'); tmp.write_text(json.dumps({'returncode':code})); tmp.replace(BRIDGE/(token+'.result.json')); claimed.unlink()
    time.sleep(2)
