"""Simple car rental decision support dashboard."""
import sqlite3
import pandas as pd
import plotly.express as px
import streamlit as st
from db import DB_PATH, ensure_views, query

st.set_page_config(page_title="Car Rental Analysis", layout="wide")
st.title("Car Rental Decision Support")
try:
    ensure_views()
except (FileNotFoundError, sqlite3.Error) as exc:
    st.error(str(exc))
    st.stop()

view = st.sidebar.radio("View", ["Rental mix", "Profitability", "Customer profile", "Revenue forecast", "Price impact"])
basis_label = st.sidebar.radio("Revenue basis", ["Recorded payments", "Estimated"], index=0)
revenue_col = "recorded_revenue" if basis_label == "Recorded payments" else "est_revenue"
coverage = "paid bookings only (35% of bookings)" if revenue_col == "recorded_revenue" else "all bookings; rate-based estimate"
st.caption(f"Revenue basis: {basis_label} — {coverage}.")

def show(df, title, fig, insight, sql=""):
    st.subheader(title)
    if df.empty:
        st.info("No data for this filter")
        return
    st.dataframe(df, use_container_width=True, hide_index=True)
    if fig is not None:
        st.plotly_chart(fig, use_container_width=True)
    st.caption("Insight: " + insight)
    if sql:
        with st.expander("Generated SQL"):
            st.code(sql, language="sql")

if view == "Rental mix":
    yrs = ["All"] + [str(y) for y in query("SELECT DISTINCT year FROM v_booking ORDER BY year").year.tolist()]
    year = st.sidebar.selectbox("Year", yrs)
    cats = ["All"] + query("SELECT DISTINCT category FROM v_booking ORDER BY category").category.tolist()
    category = st.sidebar.selectbox("Category drill-down", cats)
    filters = {"year": year, "category": category}
    clauses, params = [], []
    if year != "All": clauses.append("year = ?"); params.append(int(year))
    if category != "All": clauses.append("category = ?"); params.append(category)
    wc = " WHERE " + " AND ".join(clauses) if clauses else ""
    group = "category" if category == "All" else "model"
    sql = f"SELECT {group}, COUNT(*) bookings, ROUND(100.0*COUNT(*)/(SELECT COUNT(*) FROM v_booking{wc}),2) share_pct FROM v_booking{wc} GROUP BY {group} ORDER BY bookings DESC"
    df = query(sql, params + params)
    fig = px.pie(df, names=group, values="bookings", title="Booking share")
    show(df, "Rental mix", px.bar(df, x=group, y="bookings", title="Bookings by " + group) if not df.empty else None,
         f"Largest group: {df.iloc[0][group]} ({df.iloc[0]['share_pct']}%)" if not df.empty else "", sql)
    if not df.empty:
        st.plotly_chart(fig, use_container_width=True)

elif view == "Profitability":
    ys = query("SELECT DISTINCT year FROM v_booking ORDER BY year").year.tolist()
    choices = ["All years"] + [str(y) for y in ys]
    year = st.sidebar.selectbox("Year", choices)
    if year == "All years":
        condition, params = "", []
    else:
        condition, params = " WHERE year = ?", [int(year)]
    rev = query(f"SELECT category, SUM({revenue_col}) revenue FROM v_booking{condition}" + (" AND " if condition else " WHERE ") + f"{revenue_col} IS NOT NULL GROUP BY category", params)
    cost = query(f"SELECT category, SUM(cost) cost FROM v_costs{condition} GROUP BY category", params)
    df = rev.merge(cost, on="category", how="left").fillna({"cost":0})
    df["profit"] = df.revenue - df.cost
    df["margin_pct"] = (100*df.profit/df.revenue).round(2).where(df.revenue.ne(0))
    fig = px.bar(df, x="category", y=["revenue", "cost", "profit"], barmode="group", title="Revenue, maintenance cost and profit") if not df.empty else None
    sql = f"SELECT category, SUM({revenue_col}) revenue FROM v_booking WHERE {revenue_col} IS NOT NULL" + (" AND year = ?" if year != "All years" else "") + " GROUP BY category; SELECT category, SUM(cost) cost FROM v_costs" + (" WHERE year = ?" if year != "All years" else "") + " GROUP BY category"
    show(df, "Profitability by category", fig, f"Highest revenue category: {df.sort_values('revenue',ascending=False).iloc[0].category}" if not df.empty else "", sql)
    if revenue_col == "recorded_revenue": st.warning("Maintenance costs cover the whole fleet while recorded revenue covers paid bookings only. Profit is understated; use Estimated for broader coverage.")

elif view == "Customer profile":
    has_demographics = not query("SELECT name FROM sqlite_master WHERE type='table' AND name='customer_demographics'").empty
    unavailable = "not available in dataset"
    choices = ["Age band", "Membership"]
    if has_demographics:
        choices += ["Income band (GENERATED)", "Education (GENERATED)", "Marital status (GENERATED)"]
    else:
        choices += [f"Income band — {unavailable}", f"Education — {unavailable}", f"Marital status — {unavailable}"]
    dimension = st.sidebar.selectbox("Profile dimension", choices)
    field_map = {
        "Age band": "p.age_band",
        "Membership": "p.membership_tier",
        "Income band (GENERATED)": "p.income_band",
        "Education (GENERATED)": "p.education",
        "Marital status (GENERATED)": "p.marital_status",
    }
    field = field_map.get(dimension)
    if has_demographics and field and "(GENERATED)" in dimension:
        sql = f"SELECT {field} profile, b.category, COUNT(*) bookings, ROUND(100.0*COUNT(*)/SUM(COUNT(*)) OVER(PARTITION BY {field}),2) row_pct FROM v_customer_profile p JOIN v_booking b USING(customer_id) GROUP BY {field}, b.category ORDER BY {field}, b.category"
        df = query(sql)
        wide = df.pivot(index="profile", columns="category", values="row_pct").fillna(0).reset_index() if not df.empty else pd.DataFrame()
        lead = df.groupby("category").bookings.sum().idxmax() if not df.empty else ""
        show(df, "Customer profile by category", px.bar(wide, x="profile", y=[c for c in wide.columns if c!="profile"], barmode="stack", title="Category share within profile (%)") if not df.empty else None, f"Most frequently selected category across these profile groups: {lead}." if lead else "", sql)
    elif dimension in ("Age band", "Membership"):
        field = "age_band" if dimension == "Age band" else "membership_tier"
        sql = f"SELECT {field} profile, category, COUNT(*) bookings, ROUND(100.0*COUNT(*)/SUM(COUNT(*)) OVER(PARTITION BY {field}),2) row_pct FROM v_booking GROUP BY {field}, category ORDER BY {field}, category"
        df = query(sql)
        wide = df.pivot(index="profile", columns="category", values="row_pct").fillna(0).reset_index() if not df.empty else pd.DataFrame()
        lead = df.groupby("category").bookings.sum().idxmax() if not df.empty else ""
        show(df, "Customer profile by category", px.bar(wide, x="profile", y=[c for c in wide.columns if c!="profile"], barmode="stack", title="Category share within profile (%)") if not df.empty else None, f"Most frequently selected category across these profile groups: {lead}." if lead else "", sql)
    else:
        st.info("This demographic field is not present in the supplied dataset.")

elif view == "Revenue forecast":
    horizon = st.sidebar.slider("Forecast horizon (months)", 1, 24, 12)
    method = st.sidebar.selectbox("Forecast method", ["Seasonal", "Linear trend", "Average growth"])
    hist = query(f"SELECT month, SUM({revenue_col}) revenue FROM v_booking WHERE {revenue_col} IS NOT NULL GROUP BY month ORDER BY month")
    if len(hist):
        series = hist.set_index(pd.PeriodIndex(hist.month, freq="M")).revenue.astype(float).asfreq("M")
        series = series.interpolate(limit_direction="both")
        if method == "Seasonal":
            growth = series.tail(12).sum()/series.iloc[-24:-12].sum()-1 if len(series)>=24 and series.iloc[-24:-12].sum() else 0
            forecast = [float(series.iloc[-12+i%12])*(1+growth)**(i//12+1) for i in range(horizon)]
        elif method == "Linear trend":
            forecast = pd.Series(range(len(series),len(series)+horizon)).pipe(lambda x: __import__('numpy').polyval(__import__('numpy').polyfit(range(len(series)),series.values,1),x)).tolist()
        else:
            growth = series.pct_change().replace([float('inf'),-float('inf')],pd.NA).dropna().mean()
            forecast = [float(series.iloc[-1])*(1+(0 if pd.isna(growth) else growth))**(i+1) for i in range(horizon)]
        dates = pd.period_range(series.index[-1]+1, periods=horizon, freq="M").astype(str)
        residual = series.diff().dropna()
        band = 1.96*float(residual.std()) if len(residual)>1 else 0
        fdf = pd.DataFrame({"month":dates,"forecast_revenue":forecast,"lower_95":[v-band for v in forecast],"upper_95":[v+band for v in forecast]})
        chart = pd.concat([hist.assign(type="History").rename(columns={"revenue":"value"})[["month","value","type"]], fdf[["month","forecast_revenue"]].rename(columns={"forecast_revenue":"value"}).assign(type="Forecast")])
        fig = px.line(chart,x="month",y="value",color="type",title="Monthly revenue and forecast")
        fig.add_scatter(x=dates,y=fdf.upper_95,mode="lines",line={"width":0},showlegend=False,hoverinfo="skip")
        fig.add_scatter(x=dates,y=fdf.lower_95,mode="lines",line={"width":0},fill="tonexty",fillcolor="rgba(99,110,250,0.16)",name="95% band")
        direction = "above" if fdf.forecast_revenue.mean() >= series.iloc[-1] else "below"
        show(fdf, "Revenue forecast", fig, f"Average forecast revenue is {direction} the latest historical month. Seasonal repeats last year's monthly pattern; linear methods ignore seasonality.", f"SELECT month, SUM({revenue_col}) revenue FROM v_booking WHERE {revenue_col} IS NOT NULL GROUP BY month ORDER BY month")
    else: st.info("No data for this filter")

else:
    dp = st.sidebar.slider("Price change (%)", -30, 30, 0)/100
    eps = st.sidebar.slider("Elasticity assumption (not estimated from data)", -3.0, 0.0, -0.8, 0.1)
    cats = ["All"] + query("SELECT DISTINCT category FROM v_booking ORDER BY category").category.tolist()
    category = st.sidebar.selectbox("Category", cats)
    base = query(f"SELECT category, SUM({revenue_col}) baseline FROM v_booking WHERE year=2025 AND {revenue_col} IS NOT NULL GROUP BY category")
    if category != "All": base = base[base.category.eq(category)]
    base["scenario"] = base.baseline*(1+dp)*(1+eps*dp)
    base["delta"] = base.scenario-base.baseline
    base["delta_pct"] = (100*base.delta/base.baseline).where(base.baseline.ne(0))
    fig = px.bar(base,x="category",y=["baseline","scenario"],barmode="group",title="2025 baseline vs price scenario") if not base.empty else None
    show(base, "Price impact", fig, "Revenue rises with price only while |elasticity| < 1." if abs(eps)<1 else "Under this elasticity assumption, revenue does not rise with price.", f"SELECT category, SUM({revenue_col}) baseline FROM v_booking WHERE year=2025 AND {revenue_col} IS NOT NULL GROUP BY category")
    st.caption(f"Scenario uses price change {dp:+.0%} and elasticity {eps:.1f}; costs held fixed. Assumption, not estimated demand response.")
