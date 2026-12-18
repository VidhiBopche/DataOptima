
import os
import boto3
from dotenv import load_dotenv

load_dotenv()

region = os.environ["AWS_REGION"]
bucket = os.environ["S3_BUCKET"]

session = boto3.Session(
    profile_name=os.getenv("AWS_PROFILE")
)

cloudwatch = session.client(
    "cloudwatch",
    region_name=region
)

print("Fetching available CloudWatch metrics...")
print("Bucket:", bucket)
print("Region:", region)

paginator = cloudwatch.get_paginator("list_metrics")

count = 0

for page in paginator.paginate(
    Namespace="AWS/S3",
    Dimensions=[
        {
            "Name": "BucketName",
            "Value": bucket
        }
    ]
):

    for metric in page["Metrics"]:

        count += 1

        print("\nMetric:", metric["MetricName"])

        for dimension in metric["Dimensions"]:

            print(
                dimension["Name"],
                ":",
                dimension["Value"]
            )

print("\n===== CLOUDWATCH SUMMARY =====")
print("Total available metrics:", count)

if count == 0:
    print("No metrics available yet.")
else:
    print("CloudWatch metric discovery successful!")
