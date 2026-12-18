from actual_monitoring import render_actual_monitoring
from live_monitoring import render_live_monitoring
from savings_calculator import render_savings_calculator
import streamlit as st
import pandas as pd
from plotly import express as px
from plotly import graph_objects as go

from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "data" / "processed"

st.set_page_config(
    page_title="DataOptima",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

STYLE_FILE = Path(__file__).parent / "style.css"

if STYLE_FILE.exists():
    st.markdown(
        f"<style>{STYLE_FILE.read_text(encoding='utf-8')}</style>",
        unsafe_allow_html=True
    )





@st.cache_data
def load_data(filename, modified_time):
    return pd.read_csv(BASE / filename)


def read_report(filename):

    path = BASE / filename

    if not path.exists():
        st.error(f"Missing report: {filename}")
        st.stop()

    return load_data(
        filename,
        path.stat().st_mtime_ns
    )


def money(value):
    return f"${value:,.2f}"


# ======================================
# SIDEBAR
# ======================================

st.sidebar.title("📊 DataOptima")

st.sidebar.caption(
    "Intelligent AWS Cost Optimization"
)

page = st.sidebar.radio(
    "Navigation",
    [
        "Executive Overview",
        "S3 Analytics",
        "SafeSavings",
        "Format Optimization",
        "Lifecycle Optimization",
        "Glue ETL Analytics",
        "Cost Forecasting",
        "Anomaly Detection",
        "Recommendations",
        "Savings Calculator",
        "Live Cost Monitoring",
        "Actual AWS Monitoring"
    ]
)

st.sidebar.divider()

st.sidebar.info(
    "Prototype mode: collected AWS pricing "
    "with local benchmarks and simulated workloads."
)

if st.sidebar.button("Refresh Reports"):
    st.cache_data.clear()
    st.rerun()

st.sidebar.caption("DataOptima v1.0 | Read-only")

# ======================================
# 1. EXECUTIVE OVERVIEW
# ======================================

    
if page == "Executive Overview":

    st.caption("WORKSPACE / EXECUTIVE OVERVIEW")

    st.title("Cloud Cost Intelligence")

    st.caption(
        "Monitor. Optimize. Save."
    )

    glue = read_report(
        "glue_optimization_report.csv"
    )

    recommendations = read_report(
        "prioritized_recommendations.csv"
    )

    # Financial calculations

    current = glue["current_monthly_cost"].sum()

    optimized = glue["estimated_monthly_cost"].sum()

    savings = current - optimized

    reduction = (
        savings / current * 100
        if current > 0 else 0
    )

    annual_current = current * 12

    annual_optimized = optimized * 12

    annual_savings = savings * 12

    # Main KPI cards

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Current Monthly Cost",
        money(current)
    )

    c2.metric(
        "Optimized Monthly Cost",
        money(optimized)
    )

    c3.metric(
        "Potential Monthly Savings",
        money(savings)
    )

    c4.metric(
        "Potential Cost Reduction",
        f"{reduction:.2f}%"
    )

    st.info(
        "All financial KPIs above represent simulated "
        "Glue workloads using collected AWS pricing. "
        "They are not actual AWS bills."
    )

    # Annual financial summary

    st.subheader("Annual Financial Impact")

    a1, a2, a3, a4 = st.columns(4)

    a1.metric(
        "Current Annual Cost",
        money(annual_current)
    )

    a2.metric(
        "Optimized Annual Cost",
        money(annual_optimized)
    )

    a3.metric(
        "Potential Annual Savings",
        money(annual_savings)
    )

    a4.metric(
        "Optimization Scenarios",
        len(recommendations)
    )

    st.divider()

    # Chart layout

    left, right = st.columns([1.5, 1])

    with left:

        st.subheader("ETL Cost Optimization")

        chart_data = glue[[
            "job_name",
            "current_monthly_cost",
            "estimated_monthly_cost"
        ]].copy()

        chart_data["job_name"] = (
            chart_data["job_name"]
            .str.replace("_", " ", regex=False)
        )

        chart_data = chart_data.sort_values(
            "current_monthly_cost"
        )

        fig = go.Figure()

        fig.add_trace(go.Bar(
            y=chart_data["job_name"],
            x=chart_data["current_monthly_cost"],
            name="Current Cost",
            orientation="h",
            marker_color="#64748B",
            hovertemplate="$%{x:,.2f}<extra></extra>"
        ))

        fig.add_trace(go.Bar(
            y=chart_data["job_name"],
            x=chart_data["estimated_monthly_cost"],
            name="Optimized Cost",
            orientation="h",
            marker_color="#34D399",
            hovertemplate="$%{x:,.2f}<extra></extra>"
        ))

        fig.update_layout(
            barmode="group",
            height=400,
            xaxis_title="Monthly Cost (USD)",
            yaxis_title=None,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            legend=dict(
                orientation="h",
                y=1.12
            ),
            margin=dict(
                l=10,
                r=20,
                t=50,
                b=30
            )
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    with right:

        st.subheader("Recommendation Priorities")

        priority_order = [
            "CRITICAL",
            "HIGH",
            "MEDIUM",
            "LOW",
            "NO SAVINGS"
        ]

        priority_colors = {
            "CRITICAL": "#EF4444",
            "HIGH": "#F97316",
            "MEDIUM": "#EAB308",
            "LOW": "#38BDF8",
            "NO SAVINGS": "#64748B"
        }

        counts = (
            recommendations["priority"]
            .value_counts()
            .reindex(priority_order, fill_value=0)
            .rename_axis("priority")
            .reset_index(name="count")
        )

        fig = px.bar(
            counts,
            x="count",
            y="priority",
            color="priority",
            orientation="h",
            text="count",
            color_discrete_map=priority_colors,
            category_orders={
                "priority": priority_order
            }
        )

        fig.update_layout(
            height=400,
            showlegend=False,
            xaxis_title="Recommendations",
            yaxis_title=None,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(
                l=10,
                r=20,
                t=20,
                b=30
            )
        )

        fig.update_yaxes(
            autorange="reversed"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    # Annual cost comparison

    st.subheader("Annual Expenditure Comparison")

    annual_data = pd.DataFrame({
        "Scenario": [
            "Before Optimization",
            "After Optimization"
        ],
        "Annual Cost": [
            annual_current,
            annual_optimized
        ]
    })

    fig = px.bar(
        annual_data,
        x="Annual Cost",
        y="Scenario",
        color="Scenario",
        orientation="h",
        text_auto=".2f",
        color_discrete_map={
            "Before Optimization": "#64748B",
            "After Optimization": "#34D399"
        }
    )

    fig.update_layout(
        height=250,
        showlegend=False,
        xaxis_title="Annual Cost (USD)",
        yaxis_title=None,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    # Recommendation summary

    st.subheader("Optimization Opportunities")

    display = recommendations[[
        "service",
        "optimization_strategy",
        "scenario",
        "potential_annual_savings",
        "priority",
        "approval_status"
    ]].copy()

    display.columns = [
        "AWS Service",
        "Optimization Strategy",
        "Scenario",
        "Annual Savings (USD)",
        "Priority",
        "Approval Status"
    ]

    st.dataframe(
        display,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Annual Savings (USD)":
                st.column_config.NumberColumn(
                    format="$%.4f"
                )
        }
    )

    st.download_button(
        "Download Executive Report",
        display.to_csv(index=False),
        file_name="dataoptima_executive_report.csv",
        mime="text/csv"
    )

    st.caption(
        "S3 scenarios may represent alternative "
        "optimizations or different dataset sizes. "
        "Their savings must not be added together. "
        "All recommendations require validation."
    )



# ======================================
# 2. S3 ANALYTICS
# ======================================

elif page == "S3 Analytics":

    st.title("AWS S3 Cost Analytics")

    df = read_report(
        "combined_cost_report.csv"
    )

    st.warning(
        "Request usage is simulated. "
        "Storage estimates use collected metadata."
    )

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "Download S3 Cost Report",
        df.to_csv(index=False),
        file_name="s3_cost_report.csv",
        mime="text/csv"
    )


# ======================================
# 3. SAFESAVINGS
# ======================================

elif page == "SafeSavings":

    st.title("SafeSavings Engine")

    df = read_report(
        "safe_savings_report.csv"
    )

    col1, col2 = st.columns(2)

    col1.metric(
        "Objects Evaluated",
        len(df)
    )

    col2.metric(
        "Eligible Annual Savings",
        f"${df['eligible_annual_savings'].sum():.8f}"
    )

    st.info(
        "All deletion candidates require manual "
        "approval and dependency revalidation."
    )

    if "decision" in df.columns:

        counts = df["decision"].value_counts().reset_index()

        counts.columns = ["decision", "count"]

        fig = px.bar(
            counts,
            x="decision",
            y="count",
            color="decision"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )


# ======================================
# 4. FORMAT OPTIMIZATION
# ======================================

elif page == "Format Optimization":

    st.title("Storage Format Optimization")

    df = read_report(
        "format_savings_report.csv"
    )

    scenario = st.selectbox(
        "Select Dataset Scenario",
        df["scenario"].unique()
    )

    selected = df[
        df["scenario"] == scenario
    ]

    fig = px.bar(
        selected,
        x="format",
        y="optimized_gb",
        color="format",
        title="Storage Size Comparison",
        labels={
            "optimized_gb": "Storage Size (GB)"
        }
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    fig = px.bar(
        selected,
        x="format",
        y="annual_savings",
        color="format",
        title="Potential Annual Storage Savings"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.dataframe(
        selected,
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "Gross storage-only estimates. "
        "Alternative formats must not be added together."
    )


# ======================================
# 5. LIFECYCLE OPTIMIZATION
# ======================================

elif page == "Lifecycle Optimization":

    st.title("S3 Lifecycle Optimization")

    df = read_report(
        "net_savings_report.csv"
    )

    st.warning(
        "Simulated access patterns and illustrative "
        "retrieval prices."
    )

    fig = px.bar(
        df,
        x="scenario",
        y="annual_net_savings",
        color="recommended_class",
        title="Estimated Annual Net Savings"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )


# ======================================
# 6. GLUE ETL ANALYTICS
# ======================================

elif page == "Glue ETL Analytics":

    st.title("AWS Glue ETL Optimization")

    df = read_report(
        "glue_optimization_report.csv"
    )

    current = df["current_monthly_cost"].sum()

    optimized = df["estimated_monthly_cost"].sum()

    savings = current - optimized

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Current Monthly Cost",
        money(current)
    )

    c2.metric(
        "Optimized Monthly Cost",
        money(optimized)
    )

    c3.metric(
        "Potential Reduction",
        f"{savings / current * 100:.2f}%"
        if current > 0 else "0%"
    )

    fig = px.bar(
        df,
        x="job_name",
        y=[
            "current_monthly_cost",
            "estimated_monthly_cost"
        ],
        barmode="group",
        title="Current vs Optimized ETL Cost"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )

    st.warning(
        "Simulated workloads. Performance and "
        "compatibility testing are required."
    )


# ======================================
# 7. COST FORECASTING
# ======================================

elif page == "Cost Forecasting":

    st.title("Statistical Cost Forecasting")

    history = read_report(
        "historical_cost_data.csv"
    )

    future = read_report(
        "future_cost_forecast.csv"
    )

    summary = read_report(
        "forecast_financial_summary.csv"
    )

    metrics = read_report(
        "forecast_model_metrics.csv"
    )

    horizon = st.selectbox(
        "Forecast Horizon",
        [30, 90, 180]
    )

    future = future.head(horizon)

    total = future[
        "predicted_daily_cost"
    ].sum()

    st.metric(
        f"Projected {horizon}-Day Cost",
        money(total)
    )

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=history["date"],
        y=history["total_daily_cost"],
        name="Simulated Historical Cost",
        mode="lines"
    ))

    fig.add_trace(go.Scatter(
        x=future["date"],
        y=future["upper_95"],
        line=dict(width=0),
        showlegend=False
    ))

    fig.add_trace(go.Scatter(
        x=future["date"],
        y=future["lower_95"],
        fill="tonexty",
        fillcolor="rgba(34,197,94,0.15)",
        line=dict(width=0),
        name="95% Daily Prediction Interval"
    ))

    fig.add_trace(go.Scatter(
        x=future["date"],
        y=future["predicted_daily_cost"],
        name="Predicted Cost",
        line=dict(dash="dash")
    ))

    fig.update_layout(
        xaxis_title="Date",
        yaxis_title="Daily Cost (USD)"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Model Performance")

    st.dataframe(
        metrics,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Financial Projections")

    st.dataframe(
        summary,
        use_container_width=True,
        hide_index=True
    )

    st.warning(
        "Forecasts are trained on simulated usage "
        "and are not predictions of actual AWS bills."
    )


# ======================================
# 8. ANOMALY DETECTION
# ======================================

elif page == "Anomaly Detection":

    st.title("Cloud Cost Anomaly Detection")

    df = read_report(
        "cost_anomaly_analysis.csv"
    )

    anomalies = df[
        df["is_anomaly"].astype(str)
        .str.lower().eq("true")
    ]

    st.metric(
        "Detected Cost Anomalies",
        len(anomalies)
    )

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=df["date"],
        y=df["total_daily_cost"],
        mode="lines",
        name="Simulated Daily Cost"
    ))

    fig.add_trace(go.Scatter(
        x=anomalies["date"],
        y=anomalies["total_daily_cost"],
        mode="markers",
        name="Detected Anomaly",
        marker=dict(
            color="red",
            size=12
        )
    ))

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.dataframe(
        anomalies[[
            "date",
            "total_daily_cost",
            "predicted_daily_cost",
            "z_score",
            "anomaly_type"
        ]],
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "Anomalies are detected using residual "
        "Z-scores beyond ±3."
    )


# ======================================
# 9. RECOMMENDATIONS
# ======================================

elif page == "Recommendations":

    st.title("Intelligent Recommendations")

    df = read_report(
        "prioritized_recommendations.csv"
    )

    service = st.selectbox(
        "Select AWS Service",
        ["All"] + sorted(
            df["service"].unique().tolist()
        )
    )

    priorities = st.multiselect(
        "Financial Priority",
        df["priority"].unique().tolist(),
        default=df["priority"].unique().tolist()
    )

    filtered = df[
        df["priority"].isin(priorities)
    ]

    if service != "All":

        filtered = filtered[
            filtered["service"] == service
        ]

    st.metric(
        "Matching Recommendations",
        len(filtered)
    )

    st.dataframe(
        filtered,
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "Download Recommendations",
        filtered.to_csv(index=False),
        file_name="dataoptima_recommendations.csv",
        mime="text/csv"
    )

    st.warning(
        "Recommendations require manual review. "
        "No AWS resources can be modified "
        "through this dashboard."
    )


elif page == "Savings Calculator":
    render_savings_calculator()

elif page == "Live Cost Monitoring":
    render_live_monitoring()

elif page == "Actual AWS Monitoring":
    render_actual_monitoring()


st.divider()

st.caption(
    "DataOptima | Intelligent AWS Cost Optimization "
    "| Read-only prototype"
)
