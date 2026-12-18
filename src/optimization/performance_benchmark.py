
import os
import sys
import time
import statistics
import pandas as pd

from pathlib import Path

os.environ["PYSPARK_PYTHON"] = sys.executable
os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
os.environ["SPARK_LOCAL_IP"] = "127.0.0.1"

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (
    SparkSession.builder
    .appName("DataOptima-Performance-Benchmark")
    .master("local[2]")
    .config("spark.ui.enabled", "false")
    .config("spark.driver.host", "127.0.0.1")
    .config("spark.driver.bindAddress", "127.0.0.1")
    .config("spark.sql.session.timeZone", "UTC")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

files = {
    "CSV": Path("data/sample/raw/sales.csv"),
    "GZIP": Path(
        "data/processed/format_optimization/sales.csv.gz"
    ),
    "PARQUET": Path(
        "data/processed/format_optimization/sales.parquet"
    )
}

results = []
repetitions = 5

try:

    print("\n===== DATAOPTIMA PERFORMANCE BENCHMARK =====")

    for path in files.values():
        if not path.is_file():
            raise FileNotFoundError(path)

    schema = spark.read.csv(
        files["CSV"].resolve().as_uri(),
        header=True,
        inferSchema=True
    ).schema

    def load_data(file_format):

        path = files[file_format].resolve().as_uri()

        if file_format == "PARQUET":
            return spark.read.parquet(path)

        return spark.read.csv(
            path,
            header=True,
            schema=schema,
            mode="FAILFAST"
        )

    queries = {
        "Total Revenue": lambda df: df.agg(
            F.sum("total_amount").alias("revenue")
        ),

        "City Wise Sales": lambda df: df.groupBy(
            "city"
        ).agg(
            F.sum("total_amount").alias("revenue")
        ),

        "Filtered Sales": lambda df: df.filter(
            F.col("quantity") > 3
        ).agg(
            F.sum("total_amount").alias("revenue")
        )
    }

    for query_name, query in queries.items():

        print(f"\nQuery: {query_name}")

        timings = {
            file_format: []
            for file_format in files
        }

        expected = None

        # Warm-up and result validation
        for file_format in files:

            output = sorted(
                repr(row)
                for row in query(
                    load_data(file_format)
                ).collect()
            )

            if expected is None:
                expected = output

            elif output != expected:
                raise RuntimeError(
                    f"Query result mismatch: {file_format}"
                )

        # Rotate execution order
        for i in range(repetitions):

            formats = list(files)
            offset = i % len(formats)

            order = (
                formats[offset:] + formats[:offset]
            )

            for file_format in order:

                spark.catalog.clearCache()

                start = time.perf_counter()

                df = load_data(file_format)

                query(df).collect()

                elapsed = time.perf_counter() - start

                timings[file_format].append(elapsed)

        for file_format, values in timings.items():

            median_time = statistics.median(values)

            results.append({
                "format": file_format,
                "query": query_name,
                "median_time_seconds": median_time,
                "min_time_seconds": min(values),
                "max_time_seconds": max(values),
                "repetitions": repetitions,
                "result_validation": "PASSED"
            })

            print(
                f"{file_format}: "
                f"{median_time:.4f} seconds"
            )

    report = pd.DataFrame(results)

    baseline = (
        report[report["format"] == "CSV"]
        .set_index("query")["median_time_seconds"]
    )

    report["csv_baseline_seconds"] = (
        report["query"].map(baseline)
    )

    report["speedup_vs_csv"] = (
        report["csv_baseline_seconds"]
        / report["median_time_seconds"]
    )

    report["time_reduction_percentage"] = (
        1 - report["median_time_seconds"]
        / report["csv_baseline_seconds"]
    ) * 100

    print("\n===== PERFORMANCE COMPARISON =====")

    print(
        report.round(4).to_string(index=False)
    )

    report.to_csv(
        "data/processed/performance_benchmark_report.csv",
        index=False
    )

    print("\nQuery results matched across all formats!")
    print("Benchmark report exported successfully!")

finally:
    spark.stop()
