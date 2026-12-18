
import streamlit as st
import pandas as pd
import plotly.express as px


def render_savings_calculator():
   
    st.title("Interactive Savings Calculator")

    st.caption(
        "Estimate potential AWS cost savings "
        "for your own business workload."
    )

    st.info(
        "Enter your current storage and ETL usage "
        "to calculate estimated optimization savings."
    )

    # ======================================
    # 1. USER INPUTS
    # ======================================

    left, right = st.columns(2)

    with left:

        st.subheader("S3 Storage Configuration")

        storage_gb = st.number_input(
            "Current Storage Size (GB)",
            min_value=0.0,
            value=10000.0,
            step=100.0
        )

        storage_price = st.number_input(
            "Storage Price ($ per GB/month)",
            min_value=0.0,
            value=0.023,
            step=0.001,
            format="%.4f"
        )

        storage_format = st.selectbox(
            "Target Storage Format",
            ["CSV", "Parquet", "GZIP"],
            index=1
        )

        compression_rates = {
            "CSV": 0.0,
            "Parquet": 50.457179,
            "GZIP": 72.260977
        }

        compression = st.slider(
            "Expected Storage Reduction (%)",
            min_value=0.0,
            max_value=95.0,
            value=float(
                compression_rates[storage_format]
            ),
            step=0.1,
            key=f"compression_{storage_format}"
        )

    with right:

        st.subheader("Glue ETL Configuration")

        dpu_hours = st.number_input(
            "Monthly DPU Hours",
            min_value=0.0,
            value=2000.0,
            step=100.0
        )

        dpu_price = st.number_input(
            "Current Price ($ per DPU-hour)",
            min_value=0.0,
            value=0.44,
            step=0.01,
            format="%.3f"
        )

        optimized_price = st.number_input(
            "Optimized Price ($ per DPU-hour)",
            min_value=0.0,
            value=0.44,
            step=0.01,
            format="%.3f"
        )

        etl_reduction = st.slider(
            "Expected DPU-hour Reduction (%)",
            min_value=0,
            max_value=80,
            value=30,
            step=5
        )

    st.divider()

    # ======================================
    # 2. COST CALCULATIONS
    # ======================================

    optimized_storage = (
        storage_gb * (1 - compression / 100)
    )

    optimized_dpu_hours = (
        dpu_hours * (1 - etl_reduction / 100)
    )

    current_s3 = storage_gb * storage_price

    optimized_s3 = (
        optimized_storage * storage_price
    )

    current_glue = dpu_hours * dpu_price

    optimized_glue = (
        optimized_dpu_hours * optimized_price
    )

    current_total = current_s3 + current_glue

    optimized_total = (
        optimized_s3 + optimized_glue
    )

    monthly_savings = (
        current_total - optimized_total
    )

    annual_savings = monthly_savings * 12

    reduction_percentage = (
        monthly_savings / current_total * 100
        if current_total > 0 else 0
    )

    # ======================================
    # 3. FINANCIAL RESULTS
    # ======================================

    st.subheader("Estimated Financial Impact")

    c1, c2 = st.columns(2)

    c1.metric(
        "Current Monthly Cost",
        f"${current_total:,.2f}"
    )

    c2.metric(
        "Optimized Monthly Cost",
        f"${optimized_total:,.2f}"
    )

    c3, c4 = st.columns(2)

    c3.metric(
        "Potential Monthly Savings",
        f"${monthly_savings:,.2f}"
    )

    c4.metric(
        "Potential Annual Savings",
        f"${annual_savings:,.2f}"
    )

    c5, c6 = st.columns(2)

    c5.metric(
        "Potential Cost Reduction",
        f"{reduction_percentage:.2f}%"
    )

    c6.metric(
        "Storage Space Saved",
        f"{storage_gb - optimized_storage:,.2f} GB"
    )

    if monthly_savings > 0:

        st.success(
            f"Potential annual gross savings: "
            f"${annual_savings:,.2f}"
        )

    elif monthly_savings < 0:

        st.warning(
            "The selected configuration increases "
            "estimated expenditure."
        )

    else:

        st.info(
            "No financial savings under "
            "the selected configuration."
        )

    # ======================================
    # 4. COST COMPARISON
    # ======================================

    comparison = pd.DataFrame({
        "Service": ["AWS S3", "AWS Glue"],
        "Current Monthly Cost": [
            current_s3,
            current_glue
        ],
        "Optimized Monthly Cost": [
            optimized_s3,
            optimized_glue
        ]
    })

    comparison["Monthly Savings"] = (
        comparison["Current Monthly Cost"]
        - comparison["Optimized Monthly Cost"]
    )

    comparison["Annual Savings"] = (
        comparison["Monthly Savings"] * 12
    )

    fig = px.bar(
        comparison,
        x="Service",
        y=[
            "Current Monthly Cost",
            "Optimized Monthly Cost"
        ],
        barmode="group",
        color_discrete_sequence=[
            "#64748B",
            "#34D399"
        ],
        title="Current vs Optimized Monthly Cost",
        labels={
            "value": "Monthly Cost (USD)",
            "variable": "Configuration"
        }
    )

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=400
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    # ======================================
    # 5. SAVINGS BREAKDOWN
    # ======================================

    st.subheader("Service-wise Savings")

    st.dataframe(
        comparison.round(2),
        use_container_width=True,
        hide_index=True
    )

    # ======================================
    # 6. DOWNLOAD REPORT
    # ======================================

    report = pd.DataFrame([{
        "original_storage_gb": storage_gb,
        "optimized_storage_gb": optimized_storage,
        "target_format": storage_format,
        "storage_reduction_percentage": compression,
        "storage_price_per_gb": storage_price,
        "original_dpu_hours": dpu_hours,
        "optimized_dpu_hours": optimized_dpu_hours,
        "current_dpu_price": dpu_price,
        "optimized_dpu_price": optimized_price,
        "current_monthly_cost": current_total,
        "optimized_monthly_cost": optimized_total,
        "potential_monthly_savings": monthly_savings,
        "potential_annual_savings": annual_savings,
        "cost_reduction_percentage": reduction_percentage,
        "currency": "USD",
        "estimate_type": "USER_DEFINED_SCENARIO"
    }])

    st.download_button(
        "Download Savings Estimate",
        report.to_csv(index=False),
        file_name="dataoptima_custom_savings.csv",
        mime="text/csv"
    )

    st.warning(
        "These are hypothetical gross savings. "
        "Request charges, conversion costs, retrieval "
        "charges, tiered pricing and taxes are excluded. "
        "Actual compression and ETL performance "
        "must be validated before implementation."
    )
