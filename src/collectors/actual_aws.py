"""Read-only, bounded AWS observations. Optional billable APIs are opt-in."""
import argparse, json, os, time, uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]

def collect(session, bucket, region, cloudwatch=False, billing=False):
    now = datetime.now(timezone.utc)
    rows = []
    def add(kind, value, unit, scope, observed=None):
        rows.append(dict(event_id=str(uuid.uuid4()), collected_at=now.isoformat(), observed_at=(observed or now).isoformat(), kind=kind, value=float(value), unit=unit, scope=scope, source='AWS_ACTUAL'))
    def attempt(name, fn):
        try: fn()
        except Exception as exc: print(f'{name}: {type(exc).__name__}: {getattr(exc,"response",{}).get("Error",{}).get("Code", "")}', flush=True)
    def s3():
        client=session.client('s3',region_name=region)
        count=size=0
        for page in client.get_paginator('list_objects_v2').paginate(Bucket=bucket,PaginationConfig={'MaxItems':10001}):
            for obj in page.get('Contents',[]):
                if obj['Key'].endswith('/') and obj['Size']==0: continue
                count+=1; size+=obj['Size']
            if page.get('IsTruncated') or count>10000: raise RuntimeError('Inventory exceeds demo limit')
        add('S3_OBJECT_COUNT',count,'objects',bucket); add('S3_BYTES',size,'bytes',bucket)
    def glue():
        c=session.client('glue',region_name=region)
        names=c.list_jobs(MaxResults=10).get('JobNames',[])
        for name in names:
            for run in c.get_job_runs(JobName=name,MaxResults=5).get('JobRuns',[]):
                if run.get('CompletedOn') and run.get('DPUSeconds') is not None:
                    add('GLUE_DPU_HOURS',run['DPUSeconds']/3600,'DPU-hours',name+'/'+run['Id'],run['CompletedOn'])
        add('GLUE_JOBS_SAMPLE',len(names),'jobs',region)
    def cw():
        c=session.client('cloudwatch',region_name=region)
        for metric,storage,unit in [('BucketSizeBytes','StandardStorage','bytes'),('NumberOfObjects','AllStorageTypes','objects')]:
            response=c.get_metric_statistics(Namespace='AWS/S3',MetricName=metric,Dimensions=[{'Name':'BucketName','Value':bucket},{'Name':'StorageType','Value':storage}],StartTime=now-timedelta(days=4),EndTime=now,Period=86400,Statistics=['Average'])
            points=response.get('Datapoints',[])
            if points:
                p=max(points,key=lambda x:x['Timestamp']); add('CW_'+metric,p['Average'],unit,bucket,p['Timestamp'])
    
    def ce():
        c = session.client('ce', region_name='us-east-1')

        end = now.date()
        start = end.replace(day=1)

        if start == end:
            start = end - timedelta(days=1)

        params = {
            'TimePeriod': {
                'Start': str(start),
                'End': str(end)
            },
            'Granularity': 'MONTHLY',
            'Metrics': ['UnblendedCost'],
            'GroupBy': [
                {
                    'Type': 'DIMENSION',
                    'Key': 'SERVICE'
                }
            ]
        }

        from decimal import Decimal

        totals = {}
        services = {}
        estimated = {}

        while True:
            result = c.get_cost_and_usage(**params)

            for period in result['ResultsByTime']:

                period_start = period['TimePeriod']['Start']
                period_end = period['TimePeriod']['End']

                key = (period_start, period_end)

                estimated[key] = (
                    estimated.get(key, False)
                    or period.get('Estimated', False)
                )

                for group in period.get('Groups', []):

                    service = group['Keys'][0]
                    cost = group['Metrics']['UnblendedCost']

                    amount = Decimal(cost['Amount'])
                    unit = cost['Unit']

                    service_key = (key, service, unit)
                    total_key = (key, unit)

                    services[service_key] = (
                        services.get(service_key, Decimal('0'))
                        + amount
                    )

                    totals[total_key] = (
                        totals.get(total_key, Decimal('0'))
                        + amount
                    )

            token = result.get('NextPageToken')

            if not token:
                break

            params['NextPageToken'] = token

        for (key, service, unit), amount in services.items():

            period_start, period_end = key

            scope = (
                f'{service} | {period_start} to '
                f'{period_end} (exclusive); '
                f'estimated={estimated[key]}'
            )

            observed = datetime.fromisoformat(
                period_end
            ).replace(tzinfo=timezone.utc)

            add(
                'BILLING_SERVICE',
                amount,
                unit,
                scope,
                observed
            )

        for (key, unit), amount in totals.items():

            period_start, period_end = key

            scope = (
                f'{period_start} to {period_end} '
                f'(exclusive); estimated={estimated[key]}'
            )

            observed = datetime.fromisoformat(
                period_end
            ).replace(tzinfo=timezone.utc)

            add(
                'BILLING_UNBLENDED',
                amount,
                unit,
                scope,
                observed
            )

    attempt('S3',s3); attempt('Glue',glue)
    if cloudwatch: attempt('CloudWatch',cw)
    if billing: attempt('Cost Explorer',ce)
    return rows

def main():
    import boto3
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env',encoding='utf-8-sig')
    p=argparse.ArgumentParser(); p.add_argument('--cloudwatch',action='store_true'); p.add_argument('--billing',action='store_true'); p.add_argument('--kafka',action='store_true'); p.add_argument('--interval',type=int,default=0); a=p.parse_args()
    if a.interval and a.interval<300: p.error('Minimum interval 300 seconds')
    if a.billing and a.interval: p.error('Billing is one-shot only')
    session=boto3.Session(profile_name=os.getenv('AWS_PROFILE')); producer=None
    if a.kafka:
        from kafka import KafkaProducer
        producer=KafkaProducer(bootstrap_servers='127.0.0.1:9092',value_serializer=lambda v:json.dumps(v).encode(),acks='all')
    try:
        while True:
            rows=collect(session,os.environ['S3_BUCKET'],os.environ['AWS_REGION'],a.cloudwatch,a.billing)
            if not rows: raise SystemExit('No AWS observations collected')
            out=ROOT/'data'/'actual_aws.json'; out.parent.mkdir(exist_ok=True); tmp=out.with_suffix('.tmp'); tmp.write_text(json.dumps(rows),encoding='utf-8'); tmp.replace(out)
            if producer:
                for row in rows: producer.send('dataoptima-actual',row).get(timeout=15)
            print(f'Collected {len(rows)} actual AWS observations',flush=True)
            if not a.interval: break
            time.sleep(a.interval)
    finally:
        if producer: producer.close()
if __name__=='__main__': main()
