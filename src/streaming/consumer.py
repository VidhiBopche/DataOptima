import os, sys
from pathlib import Path
from dotenv import load_dotenv
import pymysql
from pyspark.sql import SparkSession, functions as F
from model import TOPIC, RATES
ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT/'.env')
os.environ['PYSPARK_PYTHON'] = sys.executable
os.environ['PYSPARK_DRIVER_PYTHON'] = sys.executable

def connection():
    return pymysql.connect(host=os.environ['DB_HOST'],port=int(os.getenv('DB_PORT','3306')),user=os.environ['DB_USER'],password=os.environ['DB_PASSWORD'],database=os.environ['DB_NAME'])

def write_batch(df, batch_id):
    conn = connection()
    try:
        with conn.cursor() as c:
            rows = [(r.event_id,r.event_time,r.kind,r.units,r.estimated_cost,int(r.anomaly),r.source) for r in df.toLocalIterator()]
            if rows:
                c.executemany('INSERT INTO streaming_usage(event_id,event_time,kind,units,estimated_cost,anomaly,source) VALUES (%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE event_id=streaming_usage.event_id',rows)
        conn.commit()
        print(f'Batch {batch_id}: {len(rows)} valid events',flush=True)
    finally:
        conn.close()

def main():
    conn=connection(); conn.close()
    spark=(SparkSession.builder.master('local[2]').appName('DataOptimaLive').config('spark.sql.session.timeZone','UTC').config('spark.sql.shuffle.partitions','2').config('spark.jars.packages','org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.3').getOrCreate())
    spark.sparkContext.setLogLevel('WARN')
    raw=spark.readStream.format('kafka').option('kafka.bootstrap.servers','127.0.0.1:9092').option('subscribe',TOPIC).option('startingOffsets','earliest').option('maxOffsetsPerTrigger',500).load()
    df=raw.select(F.from_json(F.col('value').cast('string'),'event_id STRING,event_time STRING,kind STRING,units DOUBLE,source STRING').alias('e')).select('e.*').withColumn('event_time',F.to_timestamp('event_time'))
    df=df.filter(F.col('event_id').rlike('^[0-9a-f-]{36}$') & F.col('event_time').isNotNull() & F.col('kind').isin(*RATES) & F.col('units').between(0,1000000) & (F.col('source')=='SIMULATED'))
    rate=F.create_map(*[v for k,r in RATES.items() for v in (F.lit(k),F.lit(r))])
    df=df.withColumn('estimated_cost',F.col('units')*rate[F.col('kind')]).withColumn('anomaly',F.when(F.col('kind')=='GLUE',F.col('units')>10).otherwise(F.col('units')>2000))
    q=df.writeStream.foreachBatch(write_batch).option('checkpointLocation',str(ROOT/'data'/'stream_checkpoint')).trigger(processingTime='10 seconds').start()
    q.awaitTermination()
if __name__=='__main__': main()

