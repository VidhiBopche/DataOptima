
import os
import boto3

from dotenv import load_dotenv

load_dotenv()


def detect_bucket_region(bucket_name):

    session = boto3.Session(
        profile_name=os.getenv("AWS_PROFILE")
    )

    s3 = session.client(
        "s3",
        region_name="us-east-1"
    )

    response = s3.get_bucket_location(
        Bucket=bucket_name
    )

    region = response["LocationConstraint"]

    # AWS returns None for N. Virginia
    if region is None:
        region = "us-east-1"

    # Legacy AWS region identifier
    elif region == "EU":
        region = "eu-west-1"

    return region


if __name__ == "__main__":

    bucket = os.environ["S3_BUCKET"]

    configured_region = os.getenv("AWS_REGION")

    actual_region = detect_bucket_region(bucket)

    print("\n===== AWS REGION DETECTION =====")

    print("Bucket:", bucket)
    print("Configured region:", configured_region)
    print("Actual bucket region:", actual_region)

    if configured_region == actual_region:
        print("Region configuration is correct!")
    else:
        print("WARNING: Region mismatch detected!")

    print("\nRegion detection completed!")
