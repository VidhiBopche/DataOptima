
import os
import sys
import gzip
import shutil
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from pathlib import Path

os.environ["PYSPARK_PYTHON"] = sys.executable
os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
os.environ["SPARK_LOCAL_IP"] = "127.0.0.1"

from pyspark.sql import SparkSession

# File paths
source = Path("data/sample/raw/sales.csv")

output_dir = Path(
    "data/processed/format_optimization"
)

output_dir.mkdir(parents=True, exist_ok=True)

gzip_path = output_dir / "sales.csv.gz"
parquet_path = output_dir / "sales.parquet"

if not source.is_file():
    raise FileNotFoundError(
        f"Source file not found: {source}"
    )

# Initialize Spark
spark = (
    SparkSession.builder
    .appName("DataOptima-Format-Optimizer")
    .master("local[2]")
    .config("spark.ui.enabled", "false")
    .config("spark.driver.host", "127.0.0.1")
    .config("spark.driver.bindAddress", "127.0.0.1")
    .config("spark.sql.session.timeZone", "UTC")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

try:

    print("\n===== DATAOPTIMA FORMAT OPTIMIZER =====")

    # Read CSV using PySpark
    df = spark.read.csv(
        source.resolve().as_uri(),
        header=True,
        inferSchema=True,
        mode="FAILFAST"
    )

    row_count = df.count()

    print("\nOriginal dataset:")
    print("Total records:", row_count)
    print("Total columns:", len(df.columns))

    df.printSchema()

    # Limit local memory usage
    if row_count > 100000:
        raise RuntimeError(
            "Dataset exceeds local conversion limit."
        )

    # Convert CSV to GZIP
    print("\nCreating GZIP file...")

    with open(source, "rb") as input_file:
        with gzip.open(
            gzip_path, "wb", compresslevel=6
        ) as output_file:

            shutil.copyfileobj(
                input_file,
                output_file
            )

    print("GZIP conversion successful!")

    # Convert Spark DataFrame to Arrow
    print("\nCreating Parquet file...")

    pandas_df = df.toPandas()

    arrow_table = pa.Table.from_pandas(
        pandas_df,
        preserve_index=False
    )

    # Write Parquet using PyArrow
    pq.write_table(
        arrow_table,
        parquet_path,
        compression="snappy",
        version="2.6",
        coerce_timestamps="us",
        allow_truncated_timestamps=False
    )

    print("Parquet conversion successful!")
    print("Parquet writer: PyArrow")

    # Verify Parquet record count
    parquet_rows = pq.ParquetFile(
        parquet_path
    ).metadata.num_rows

    if parquet_rows != row_count:
        raise RuntimeError(
            "Parquet record count mismatch."
        )
    print("Parquet records:", parquet_rows)

    # Calculate actual file sizes
    csv_size = source.stat().st_size
    gzip_size = gzip_path.stat().st_size
    parquet_size = parquet_path.stat().st_size

    # Generate comparison report
    report = pd.DataFrame({
        "format": ["CSV", "GZIP", "PARQUET"],
        "size_bytes": [
            csv_size,
            gzip_size,
            parquet_size
        ],
        "writer": [
            "ORIGINAL",
            "PYTHON_GZIP",
            "PYARROW"
        ]
    })

    report["size_kib"] = (
        report["size_bytes"] / 1024
    )

    report["storage_saved_bytes"] = (
        csv_size - report["size_bytes"]
    )

    report["reduction_percentage"] = (
        (csv_size - report["size_bytes"])
        / csv_size * 100
    )

    report["compression_ratio"] = (
        csv_size / report["size_bytes"]
    )

    print("\n===== FILE FORMAT COMPARISON =====")

    print(
        report.round(2).to_string(index=False)
    )

    # Export results
    report.to_csv(
        "data/processed/format_comparison_report.csv",
        index=False
    )

    print("\nComparison report exported!")
    print("Original CSV preserved.")
    print("Format optimization completed!")
finally:
    spark.stop()
