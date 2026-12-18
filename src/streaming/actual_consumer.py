import os, sys
from pathlib import Path
from dotenv import load_dotenv
import pymysql
from pyspark.sql import SparkSession, functions as F
ROOT=Path(__file__).resolve().parents[2]
load_dotenv(ROOT/'.env',encoding='utf-8-sig')
os.environ['PYSPARK_PYTHON']=sys.executable
os.environ['PYSPARK_DRIVER_PYTHON']=sys.executable

def write_batch(df,batch_id):
    conn=pymysql.connect(host=os.environ['DB_HOST'],port=int(os.getenv('DB_PORT','3306')),user=os.environ['DB_USER'],password=os.environ['DB_PASSWORD'],database=os.environ['DB_NAME'])
    try:
        with conn.cursor() as c:
            rows=[tuple(r) for r in df.toLocalIterator()]
            if rows: c.executemany('INSERT INTO actual_aws_observations(event_id,collected_at,observed_at,kind,value,unit,scope,source) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE event_id=actual_aws_observations.event_id',rows)
        conn.commit(); print(f'Actual batch {batch_id}: {len(rows)} observations',flush=True)
    finally: conn.close()

def main():
    spark=SparkSession.builder.master('local[2]').appName('DataOptimaActual').config('spark.sql.session.timeZone','UTC').config('spark.sql.shuffle.partitions','2').config('spark.jars.packages','org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.3').getOrCreate()
    spark.sparkContext.setLogLevel('WARN')
    raw=spark.readStream.format('kafka').option('kafka.bootstrap.servers','127.0.0.1:9092').option('subscribe','dataoptima-actual').option('startingOffsets','earliest').option('maxOffsetsPerTrigger',500).load()
    df=raw.select(F.from_json(F.col('value').cast('string'),'event_id STRING,collected_at STRING,observed_at STRING,kind STRING,value DOUBLE,unit STRING,scope STRING,source STRING').alias('e')).select('e.*')
    # Use UTC strings for MySQL to avoid driver local timezone conversion.
    for col in ('collected_at','observed_at'): df=df.withColumn(col,F.date_format(F.to_timestamp(col),'yyyy-MM-dd HH:mm:ss.SSSSSS'))
    df=df.dropna().filter((F.col('source')=='AWS_ACTUAL') & F.col('event_id').rlike('^[0-9a-f-]{36}$') & ~F.isnan('value') & (F.abs(F.col('value'))<1e30) & (F.length('scope')<=512) & (F.length('kind')<=64) & (F.length('unit')<=32))
    df.writeStream.foreachBatch(write_batch).option('checkpointLocation',str(ROOT/'data'/'actual_checkpoint')).trigger(processingTime='10 seconds').start().awaitTermination()
if __name__=='__main__': main()
