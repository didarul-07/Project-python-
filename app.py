import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

# Configure Page
st.set_page_config(page_title="Air Quality Dashboard", layout="wide")
st.title("💨 Air Quality Dashboard")

# Load preprocessed dataset
@st.cache_data
def load_data():
    # In your GitHub repo, you can upload a sample of the CSV or place it in the same directory
    # For this script, we point to the Google Drive file or a relative path 'air_quality_processed.csv'
    try:
        df = pd.read_csv("air_quality_index_dataset.csv")
    except:
        # Fallback to absolute Google Drive path if running locally with Drive mounted
        df = pd.read_csv("/content/drive/MyDrive/python /air_quality_processed.csv")
    df["datetime"] = pd.to_datetime(df["Date"].astype(str) + " " + df["Time"].astype(str))
    return df

try:
    df = load_data()
except Exception as e:
    st.error(f"Error loading data: {e}")
    st.info("Please ensure 'air_quality_processed.csv' is in the same directory as this app.")
    st.stop()

# Sidebar Controls
st.sidebar.header("Dashboard Filters")

POLLUTANTS = ["SO2", "NO", "NO2", "NOX", "CO", "CO_8hr", "O3", "O3_8hr", "PM2.5", "PM10"]
METEO = ["Wind_Speed", "Wind_Dir", "Temperature", "RH", "Solar_Rad", "BP", "Rain"]
THRESHOLDS = {"PM2.5": 15, "PM10": 45, "NO2": 25, "SO2": 40, "O3_8hr": 100}
COMPASS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]

pollutant = st.sidebar.selectbox("Select Pollutant", POLLUTANTS, index=POLLUTANTS.index("PM2.5"))

date_min = df["Datetime"].min().to_pydatetime()
date_max = df["Datetime"].max().to_pydatetime()
start_date, end_date = st.sidebar.date_input(
    "Date Range", 
    value=(date_min, date_max),
    min_value=date_min,
    max_value=date_max
)

season_options = ["All"] + list(df["Season"].dropna().unique())
season = st.sidebar.selectbox("Select Season", season_options)

agg = st.sidebar.radio("Time Aggregation", ["Hourly", "Daily", "Monthly"], index=1)

# Filter Data
mask = (df["Datetime"].dt.date >= start_date) & (df["Datetime"].dt.date <= end_date)
if season != "All":
    mask &= (df["Season"] == season)

d_filtered = df.loc[mask]

s_clean = d_filtered[pollutant].dropna()

if s_clean.empty:
    st.warning("No data available for the selected filters.")
    st.stop()

# KPIs
thr = THRESHOLDS.get(pollutant, None)
col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("Mean", f"{s_clean.mean():.2f}")
with col2:
    st.metric("Maximum", f"{s_clean.max():.2f}")
with col3:
    exceed_val = f"{(s_clean > thr).mean() * 100:.1f}%" if thr else "N/A"
    st.metric("% Above Guideline", exceed_val)
with col4:
    completeness = f"{d_filtered[pollutant].notna().mean() * 100:.1f}%"
    st.metric("Data Completeness", completeness)

# Main Plot (Time Series)
rule = {"Hourly": None, "Daily": "D", "Monthly": "MS"}[agg]
ts = d_filtered.set_index("Datetime")[pollutant]
if rule:
    ts = ts.resample(rule).mean()
ts_df = ts.reset_index()

fig_ts = px.line(ts_df, x="Datetime", y=pollutant, title=f"{pollutant}: {agg} Trend")
if thr:
    fig_ts.add_hline(y=thr, line_dash="dash", line_color="red", annotation_text="Guideline")
st.plotly_chart(fig_ts, use_container_width=True)

# Grid Visualizations
st.subheader("Detailed Distributions and Relationships")
grid1, grid2 = st.columns(2)

with grid1:
    fig_diurnal = px.box(d_filtered, x="Hour", y=pollutant, title=f"{pollutant} Diurnal Cycle")
    st.plotly_chart(fig_diurnal, use_container_width=True)

    fig_month = px.bar(d_filtered.groupby("Month_name", as_index=False)[pollutant].mean(), 
                       x="Month_name", y=pollutant, title=f"{pollutant} Monthly Average")
    st.plotly_chart(fig_month, use_container_width=True)

with grid2:
    fig_season = px.box(d_filtered, x="Season", y=pollutant, title=f"{pollutant} Seasonal Distribution")
    st.plotly_chart(fig_season, use_container_width=True)

    # Wind Rose Function
    def get_wind_rose(data):
        SECTORS = np.arange(0, 360, 22.5)
        SPEED_BINS = [0, 2, 4, 6, 8, np.inf]
        SPEED_LABELS = ["0-2", "2-4", "4-6", "6-8", ">=8"]
        w = data[["Wind_Dir", "Wind_Speed"]].dropna()
        if w.empty:
            return go.Figure().update_layout(title="Wind Rose: No Data")
        w = w.assign(
            sector=((w["Wind_Dir"] + 11.25) // 22.5 % 16) * 22.5,
            speed_bin=pd.cut(w["Wind_Speed"], bins=SPEED_BINS, labels=SPEED_LABELS, right=False)
        )
        tab = w.groupby(["sector", "speed_bin"], observed=False).size().unstack(fill_value=0).reindex(SECTORS, fill_value=0)
        tab = tab / tab.values.sum() * 100
        
        fig = go.Figure()
        for lab in SPEED_LABELS:
            if lab in tab.columns:
                fig.add_trace(go.Barpolar(r=tab[lab], theta=SECTORS, width=22.5, name=f"{lab} m/s"))
        fig.update_layout(
            title="Wind Rose (% of time)",
            polar=dict(angularaxis=dict(rotation=90, direction="clockwise", tickvals=SECTORS, ticktext=COMPASS))
        )
        return fig

    st.plotly_chart(get_wind_rose(d_filtered), use_container_width=True)
