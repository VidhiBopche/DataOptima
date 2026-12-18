
import json
import os
from pathlib import Path

import pandas as pd
import pymysql
import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]


def render_actual_monitoring():

    st.title("Actual AWS Monitoring")

    st.caption(
        "Actual AWS observations | Read-only | "
        "No simulated events included"
    )

    transport = st.radio(
        "Data path",
        ["Direct AWS snapshot", "Kafka → Spark → MySQL"],
        index=1,
        horizontal=True
    )

    @st.fragment(run_every="10s")
    def live():

        try:
            if transport == "Direct AWS snapshot":

                df = pd.DataFrame(
                    json.loads(
                        (ROOT / "data" / "actual_aws.json")
                        .read_text(encoding="utf-8")
                    )
                )
                latest_metrics = df.copy()

            else:

                load_dotenv(
                    ROOT / ".env",
                    encoding="utf-8-sig"
                )

                conn = pymysql.connect(
                    host=os.environ["DB_HOST"],
                    port=int(os.getenv("DB_PORT", "3306")),
                    user=os.environ["DB_USER"],
                    password=os.environ["DB_PASSWORD"],
                    database=os.environ["DB_NAME"],
                    connect_timeout=3,
                    cursorclass=pymysql.cursors.DictCursor
                )

                try:
                    with conn.cursor() as c:

                        c.execute("""
                            SELECT *
                            FROM actual_aws_observations
                            WHERE source = 'AWS_ACTUAL'
                            ORDER BY collected_at DESC
                            LIMIT 2000
                        """)

                        df = pd.DataFrame(c.fetchall())

                        c.execute("""
                            SELECT *
                            FROM (
                                SELECT *,
                                    ROW_NUMBER() OVER (
                                        PARTITION BY kind
                                        ORDER BY collected_at DESC,
                                                 observed_at DESC,
                                                 event_id DESC
                                    ) AS rn
                                FROM actual_aws_observations
                                WHERE source = 'AWS_ACTUAL'
                            ) AS ranked
                            WHERE rn = 1
                        """)

                        latest_metrics = pd.DataFrame(
                            c.fetchall()
                        )

                finally:
                    conn.close()

        except Exception as exc:
            st.warning(
                "Unable to load observations: "
                + type(exc).__name__
            )
            return

        if df.empty:
            st.info("Waiting for AWS observations.")
            return

        for frame in [df, latest_metrics]:

            frame["collected_at"] = pd.to_datetime(
                frame["collected_at"],
                utc=True,
                format="mixed"
            )

            frame["observed_at"] = pd.to_datetime(
                frame["observed_at"],
                utc=True,
                format="mixed"
            )

        latest_metrics = (
            latest_metrics
            .sort_values("collected_at", ascending=False)
            .drop_duplicates(subset=["kind"])
        )

        latest = df["collected_at"].max()
        now = pd.Timestamp.now(tz="UTC")

        st.caption(f"Last collection (UTC): {latest}")
        st.caption(f"Dashboard checked (UTC): {now:%Y-%m-%d %H:%M:%S}")

        st.caption("Automatic refresh: every 10 seconds")

        if (now - latest).total_seconds() > 900:
            st.warning(
                "Latest collection is older than 15 minutes. "
                "The collector may be stopped."
            )

        def metric(box, kind, label, formatter):

            rows = latest_metrics[
                latest_metrics["kind"] == kind
            ]

            if rows.empty:
                box.metric(label, "Unavailable")
                return

            row = rows.iloc[0]

            box.metric(
                label,
                formatter(float(row["value"]))
            )

            box.caption(
                f"Observed: {row['observed_at']:%Y-%m-%d %H:%M} UTC"
            )

        st.subheader("AWS Resource Overview")

        a, b, c = st.columns(3)

        metric(
            a, "S3_OBJECT_COUNT", "S3 Objects",
            lambda v: f"{v:,.0f}"
        )

        metric(
            b, "S3_BYTES", "S3 Storage",
            lambda v: f"{v / 1048576:,.3f} MiB"
        )

        metric(
            c, "GLUE_JOBS_SAMPLE", "Glue Jobs Sampled",
            lambda v: f"{v:,.0f}"
        )

        st.divider()

        st.subheader("CloudWatch & Actual Billing")

        d, e, f = st.columns(3)

        metric(
            d, "CW_BucketSizeBytes", "CloudWatch Storage",
            lambda v: f"{v / 1048576:,.3f} MiB"
        )

        metric(
            e, "CW_NumberOfObjects", "CloudWatch Objects",
            lambda v: f"{v:,.0f}"
        )

        metric(
            f, "BILLING_UNBLENDED", "AWS Unblended Cost",
            lambda v: f"${v:,.2f}" if abs(v) >= 0.005
            else f"${v:.10f}"
        )

        billing = latest_metrics[
            latest_metrics["kind"] == "BILLING_UNBLENDED"
        ]

        if not billing.empty:
            st.caption(
                "Billing period: "
                + str(billing.iloc[0]["scope"])
            )

        st.info(
            "CloudWatch storage metrics are daily observations. "
            "Billing is delayed and account-wide. "
            "CloudWatch storage shown here covers StandardStorage. "
            "Repeated billing snapshots must not be added together."
        )

        st.divider()
        
        st.subheader("Service-wise AWS Billing")

        service_rows = df[
            df["kind"] == "BILLING_SERVICE"
        ].copy()

        if not service_rows.empty:

            billing_time = service_rows["collected_at"].max()

            service_rows = service_rows[
                service_rows["collected_at"] == billing_time
            ].copy()

            service_rows["Service"] = (
                service_rows["scope"]
                .str.split("|", n=1, regex=False)
                .str[0]
                .str.strip()
            )

            service_rows["Cost (USD)"] = (
                service_rows["value"].astype(float)
            )

            breakdown = (
                service_rows.groupby(
                    "Service", as_index=False
                )["Cost (USD)"]
                .sum()
                .sort_values(
                    "Cost (USD)", ascending=False
                )
            )

            total = breakdown["Cost (USD)"].sum()

            positive = breakdown[
                breakdown["Cost (USD)"] > 0
            ]

            x, y, z = st.columns(3)

            x.metric(
                "Billing Categories",
                len(breakdown)
            )

            y.metric(
                "Net Service Cost",
                f"${total:.10f}"
            )

            z.metric(
                "Highest Positive Cost",
                positive.iloc[0]["Service"]
                if not positive.empty
                else "None"
            )

            st.caption(
                f"Billing collected: {billing_time} UTC"
            )

            st.bar_chart(
                breakdown.set_index("Service")[
                    ["Cost (USD)"]
                ]
            )

            st.dataframe(
                breakdown.style.format({
                    "Cost (USD)": "{:.10f}"
                }),
                hide_index=True
            )

            matching_total = df[
                (df["kind"] == "BILLING_UNBLENDED")
                & (df["collected_at"] == billing_time)
            ]

            if not matching_total.empty:

                reported = matching_total["value"].sum()

                if abs(total - reported) < 0.000000001:
                    st.success(
                        "Billing reconciliation passed."
                    )
                else:
                    st.warning(
                        "Billing totals do not match."
                    )

            st.download_button(
                "Download Service-wise Billing",
                data=breakdown.to_csv(index=False),
                file_name="aws_service_billing.csv",
                mime="text/csv"
            )

        else:
            st.info(
                "No service-wise billing data available."
            )

        st.divider()


        st.subheader("S3 Storage Trend")

        storage = df[df["kind"] == "S3_BYTES"].copy()

        if not storage.empty:

            storage["Storage (MiB)"] = (
                storage["value"].astype(float) / 1048576
            )

            storage = (
                storage.sort_values("collected_at")
                .set_index("collected_at")
            )

            st.line_chart(storage[["Storage (MiB)"]])

        else:
            st.info("No storage history available.")

        st.subheader("S3 Object Count Trend")

        objects = df[
            df["kind"] == "S3_OBJECT_COUNT"
        ].copy()

        if not objects.empty:

            objects["Object Count"] = objects["value"]

            objects = (
                objects.sort_values("collected_at")
                .set_index("collected_at")
            )

            st.line_chart(objects[["Object Count"]])

        else:
            st.info("No object count history available.")

        st.divider()

        st.subheader("Latest Available AWS Metrics")

        st.dataframe(
            latest_metrics.drop(
                columns=["event_id", "rn"],
                errors="ignore"
            ),
            hide_index=True
        )

        with st.expander("Recent Observation History"):

            st.dataframe(
                df,
                hide_index=True
            )

            st.download_button(
                label="Download AWS Observations",
                data=df.to_csv(index=False),
                file_name="actual_aws_observations.csv",
                mime="text/csv"
            )

        st.caption(
            "DataOptima | Actual AWS Monitoring | Read-only"
        )

    live()
