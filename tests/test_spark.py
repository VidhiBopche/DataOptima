
import os
import sys

os.environ["PYSPARK_PYTHON"] = sys.executable
os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
os.environ["SPARK_LOCAL_IP"] = "127.0.0.1"

from pyspark.sql import SparkSession

spark = (
    SparkSession.builder
    .appName("DataOptima-Spark-Test")
    .master("local[2]")
    .config("spark.ui.enabled", "false")
    .config("spark.driver.host", "127.0.0.1")
    .config("spark.driver.bindAddress", "127.0.0.1")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

try:
    print("\n===== DATAOPTIMA SPARK TEST =====")
    print("Python version:", sys.version)
    print("Spark version:", spark.version)

    data = [
        (1, "CSV", 1000),
        (2, "GZIP", 300),
        (3, "Parquet", 200)
    ]

    df = spark.createDataFrame(
        data,
        ["id", "file_format", "size_kb"]
    )

    df.show()

    print("Total records:", df.count())
    print("Spark connection successful!")

finally:
    spark.stop()
