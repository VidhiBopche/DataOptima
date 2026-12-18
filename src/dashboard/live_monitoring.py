import os
from pathlib import Path
import pandas as pd
import pymysql
import streamlit as st
from dotenv import load_dotenv

def render_live_monitoring():
    st.title('Live Cost Monitoring')
    st.warning('Simulated AWS usage streamed through Kafka. Illustrative us-east-1 rates; not actual bills. GET/PUT counts and Glue DPU-hours only.')
    load_dotenv(Path(__file__).resolve().parents[2]/'.env')
    @st.fragment(run_every='10s')
    def live():
        try:
            conn=pymysql.connect(host=os.environ['DB_HOST'],port=int(os.getenv('DB_PORT','3306')),user=os.environ['DB_USER'],password=os.environ['DB_PASSWORD'],database=os.environ['DB_NAME'],connect_timeout=3)
            try:
                with conn.cursor() as c:
                    c.execute('SELECT event_time,kind,units,estimated_cost,anomaly FROM streaming_usage WHERE event_time >= UTC_TIMESTAMP() - INTERVAL 15 MINUTE ORDER BY event_time DESC LIMIT 5000')
                    df=pd.DataFrame(c.fetchall(),columns=['event_time','kind','units','estimated_cost','anomaly'])
            finally: conn.close()
        except Exception as e:
            st.error('Streaming database unavailable. Check MySQL and run sql/streaming.sql as administrator. '+type(e).__name__); return
        a,b,c=st.columns(3); a.metric('Events (last 15 min, max 5000)',len(df)); b.metric('Estimated usage cost',f'${df.estimated_cost.sum():.4f}'); c.metric('Threshold alerts',int(df.anomaly.sum()))
        if df.empty: st.info('Waiting for streaming events'); return
        df['event_time']=pd.to_datetime(df.event_time)
        st.line_chart(df.groupby([df.event_time.dt.floor('min'),'kind']).size().unstack(fill_value=0))
        st.dataframe(df,hide_index=True)
    live()
