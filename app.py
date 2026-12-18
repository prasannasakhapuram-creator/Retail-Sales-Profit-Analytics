import io

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import bindparam, text

from db import get_engine

st.set_page_config(page_title="Sales and Profit Dashboard", layout="wide")

COLUMNS = "Order_ID, Order_Date, Region, Category, Product_Name, Sales, Discount, Profit"

# Every SQL query runs on this CTE, so the sidebar filters are applied inside MySQL.
FILTER_CTE = """WITH filtered_orders AS (
  SELECT * FROM orders
  WHERE Order_Date BETWEEN :d1 AND :d2
    AND Region IN :regions
    AND Category IN :cats
)"""


def fmt(d):
    """Show dates in a clear, readable way: 03 Jan 2014"""
    return pd.Timestamp(d).strftime("%d %b %Y")


def style(fig):
    fig.update_layout(margin=dict(t=30, b=10, l=10, r=10), legend_title_text="")
    return fig


def to_numbers(df):
    """MySQL returns DECIMAL as Decimal objects. Turn them into normal numbers."""
    for c in df.columns:
        if df[c].dtype == object:
            conv = pd.to_numeric(df[c], errors="coerce")
            if conv.notna().sum() == df[c].notna().sum():
                df[c] = conv
    return df


# ---------------------------------------------------------------- MySQL access
@st.cache_resource
def engine():
    return get_engine()


@st.cache_data(ttl=600, show_spinner="Connecting to the database...")
def load_options():
    """Date range and filter choices, read from MySQL."""
    with engine().connect() as con:
        lo, hi, n = con.execute(text("SELECT MIN(Order_Date), MAX(Order_Date), COUNT(*) FROM orders")).one()
        regions = [r[0] for r in con.execute(text("SELECT DISTINCT Region FROM orders ORDER BY Region"))]
        cats = [r[0] for r in con.execute(text("SELECT DISTINCT Category FROM orders ORDER BY Category"))]
    return lo, hi, n, regions, cats


@st.cache_data(ttl=600, show_spinner="Loading orders from MySQL...")
def load_orders(d1, d2, regions, cats):
    """Filters run inside MySQL (WHERE). Only the matching rows come to Python."""
    q = text(f"""SELECT {COLUMNS} FROM orders
                 WHERE Order_Date BETWEEN :d1 AND :d2 AND Region IN :regions AND Category IN :cats""") \
        .bindparams(bindparam("regions", expanding=True), bindparam("cats", expanding=True))
    df = pd.read_sql(q, engine(), params={"d1": d1, "d2": d2, "regions": list(regions), "cats": list(cats)})
    df.columns = [c.replace("_", " ") for c in df.columns]
    df = to_numbers(df)
    df["Order Date"] = pd.to_datetime(df["Order Date"], errors="coerce")
    df = df.dropna(subset=["Order Date", "Sales", "Profit"])
    # Feature columns
    df["Month"] = df["Order Date"].dt.to_period("M").dt.to_timestamp()
    df["Profit Margin %"] = np.where(df["Sales"] != 0, df["Profit"] / df["Sales"] * 100, 0)
    return df.reset_index(drop=True)


@st.cache_data(ttl=600)
def run_query(body, d1, d2, regions, cats):
    q = text(FILTER_CTE + "\n" + body).bindparams(bindparam("regions", expanding=True), bindparam("cats", expanding=True))
    df = pd.read_sql(q, engine(), params={"d1": d1, "d2": d2, "regions": list(regions), "cats": list(cats)})
    return to_numbers(df)


# ---------------------------------------------------------------- Connect
try:
    dmin, dmax, total_rows, all_regions, all_cats = load_options()
except Exception as e:
    st.title("Sales and Profit Dashboard")
    st.error("Couldn't connect to the MySQL database. Check the [mysql] settings in your secrets file "
             "and make sure the database is running.")
    st.caption(f"Technical detail: {type(e).__name__}")
    st.stop()

if not total_rows:
    st.title("Sales and Profit Dashboard")
    st.error("The 'orders' table is empty. Run `python load_to_mysql.py` first.")
    st.stop()

dmin, dmax = pd.Timestamp(dmin).date(), pd.Timestamp(dmax).date()

# ---------------------------------------------------------------- Sidebar
st.session_state.setdefault("regions", all_regions)
st.session_state.setdefault("cats", all_cats)
st.session_state.setdefault("dates", (dmin, dmax))


def reset_filters():
    st.session_state["regions"] = all_regions
    st.session_state["cats"] = all_cats
    st.session_state["dates"] = (dmin, dmax)


st.sidebar.title("Filters")
st.sidebar.caption(f"Data available from {fmt(dmin)} to {fmt(dmax)}")
st.sidebar.caption(f"Source: MySQL database ({total_rows:,} rows)")

st.sidebar.subheader("Time period")
dr = st.sidebar.date_input("Order date range", min_value=dmin, max_value=dmax,
                           key="dates", format="DD/MM/YYYY",
                           help="Pick a start date and an end date.")
st.sidebar.subheader("Business")
regions = st.sidebar.multiselect("Region", all_regions, key="regions")
cats = st.sidebar.multiselect("Category", all_cats, key="cats")
st.sidebar.button("Reset all filters", on_click=reset_filters, use_container_width=True)

st.title("Sales and Profit Dashboard")
st.caption("Superstore orders: sales, profit, discounts and regional performance")

if len(dr) != 2:
    st.info("Please select an end date in the sidebar to continue.")
    st.stop()
if not regions or not cats:
    st.warning("Select at least one region and one category, or click 'Reset all filters'.")
    st.stop()

f = load_orders(dr[0], dr[1], tuple(regions), tuple(cats))
if f.empty:
    st.warning("No orders match these filters. Change the filters or click 'Reset all filters'.")
    st.stop()

region_text = "All regions" if len(regions) == len(all_regions) else ", ".join(regions)
cat_text = "All categories" if len(cats) == len(all_cats) else ", ".join(cats)
st.info(f"**Showing:** {fmt(dr[0])} to {fmt(dr[1])}  |  {region_text}  |  {cat_text}  |  {len(f):,} rows  |  Source: MySQL")

# ---------------------------------------------------------------- Calculations
sales, profit = f["Sales"].sum(), f["Profit"].sum()
margin = profit / sales * 100 if sales else 0

monthly = f.groupby("Month")[["Sales", "Profit"]].sum().reset_index()
cat = f.groupby("Category")[["Sales", "Profit"]].sum()
cat["Margin %"] = (cat["Profit"] / cat["Sales"] * 100).round(1)
cat = cat.reset_index()
reg = f.groupby("Region")[["Sales", "Profit"]].sum().reset_index()

fd = f.assign(**{"Discount band": pd.cut(f["Discount"], [-0.01, 0, 0.1, 0.2, 0.3, 1.0],
                                         labels=["0%", "1-10%", "11-20%", "21-30%", "30%+"])})
disc = fd.groupby("Discount band", observed=True)["Profit"].agg(["mean", "sum", "count"]).round(1).reset_index()

worst = cat.sort_values("Margin %").iloc[0]
best_reg = reg.sort_values("Profit", ascending=False).iloc[0]
loss = f[f["Profit"] < 0]
high_disc_loss = loss[loss["Discount"] > 0.2]["Profit"].sum() / loss["Profit"].sum() * 100 if len(loss) else 0
z = (f["Profit"] - f["Profit"].mean()) / f["Profit"].std()
outliers = int((np.abs(z) > 3).sum())

# ---------------------------------------------------------------- Excel export (sidebar)
buf = io.BytesIO()
with pd.ExcelWriter(buf, engine="openpyxl") as w:
    pd.DataFrame({"KPI": ["Period", "Total sales", "Total profit", "Margin %", "Orders"],
                  "Value": [f"{fmt(dr[0])} to {fmt(dr[1])}", round(sales, 2), round(profit, 2),
                            round(margin, 2), f["Order ID"].nunique()]}).to_excel(w, sheet_name="Summary", index=False)
    cat.to_excel(w, sheet_name="By category", index=False)
    reg.to_excel(w, sheet_name="By region", index=False)
    monthly.to_excel(w, sheet_name="Monthly", index=False)
    for ws in w.book.worksheets:
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = 18
st.sidebar.divider()
st.sidebar.subheader("Export")
st.sidebar.download_button("Download Excel report", buf.getvalue(), "sales_report.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           use_container_width=True)

tab1, tab2 = st.tabs(["Dashboard", "SQL queries"])

# ---------------------------------------------------------------- Dashboard
with tab1:
    st.subheader("Key numbers")
    c1, c2, c3, c4 = st.columns(4)
    with c1.container(border=True):
        st.metric("Total sales", f"${sales:,.0f}", help="Sum of Sales for the selected filters")
    with c2.container(border=True):
        st.metric("Total profit", f"${profit:,.0f}", help="Sum of Profit for the selected filters")
    with c3.container(border=True):
        st.metric("Profit margin", f"{margin:.1f}%", help="Total profit divided by total sales")
    with c4.container(border=True):
        st.metric("Orders", f"{f['Order ID'].nunique():,}", help="Number of unique Order IDs")

    st.subheader("Monthly trend")
    st.caption("Total sales and profit for each month in the selected period.")
    fig = px.line(monthly, x="Month", y=["Sales", "Profit"], markers=True,
                  labels={"value": "Amount ($)", "variable": "", "Month": "Month"})
    fig.update_layout(hovermode="x unified")
    st.plotly_chart(style(fig), use_container_width=True)

    a, b = st.columns(2)
    with a:
        st.subheader("Profit margin by category")
        st.caption("Green means healthy margin, red means weak margin.")
        st.plotly_chart(style(px.bar(cat, x="Category", y="Margin %", color="Margin %",
                                     color_continuous_scale="RdYlGn", text="Margin %")),
                        use_container_width=True)
    with b:
        st.subheader("Sales and profit by region")
        st.caption("Compares how much each region sells and how much it earns.")
        st.plotly_chart(style(px.bar(reg, x="Region", y=["Sales", "Profit"], barmode="group",
                                     labels={"value": "Amount ($)", "variable": ""})),
                        use_container_width=True)

    st.subheader("Discount vs profit")
    st.caption("Average profit per order for each discount level. Negative bars mean the discount causes losses.")
    st.plotly_chart(style(px.bar(disc, x="Discount band", y="mean",
                                 labels={"mean": "Avg profit per order ($)", "Discount band": "Discount given"},
                                 color="mean", color_continuous_scale="RdYlGn")),
                    use_container_width=True)

    st.subheader("Insights")
    st.info(f"**{worst['Category']}** has the lowest margin: {worst['Margin %']:.1f}%.")
    st.info(f"Orders with discount above 20% cause **{high_disc_loss:.0f}%** of total losses.")
    st.info(f"**{best_reg['Region']}** earns the most profit: ${best_reg['Profit']:,.0f}.")
    st.info(f"{outliers} orders have abnormal profit (z-score above 3). Check them for pricing errors.")

    st.subheader("Recommendations")
    st.markdown(f"- Cap discounts at 20% on **{worst['Category']}**.\n"
                f"- Review pricing on loss-making products (see SQL queries tab).\n"
                f"- Push marketing in **{best_reg['Region']}** and grow weaker regions slowly.")

# ---------------------------------------------------------------- SQL (runs directly on MySQL)
with tab2:
    shown_filter = (f"WITH filtered_orders AS (\n  SELECT * FROM orders\n"
                    f"  WHERE Order_Date BETWEEN '{dr[0]}' AND '{dr[1]}'\n"
                    f"    AND Region IN ({', '.join(repr(r) for r in regions)})\n"
                    f"    AND Category IN ({', '.join(repr(c) for c in cats)})\n)")
    st.write("These queries run live on the MySQL `orders` table. The sidebar filters are applied "
             "inside MySQL with this first part, and every query below uses it:")
    st.code(shown_filter, language="sql")

    queries = {
        "Sales and profit by region": """SELECT Region, ROUND(SUM(Sales),0) AS sales, ROUND(SUM(Profit),0) AS profit,
       ROUND(SUM(Profit)*100.0/SUM(Sales),1) AS margin_pct
FROM filtered_orders GROUP BY Region ORDER BY profit DESC;""",
        "Top 10 loss-making products": """SELECT Product_Name, ROUND(SUM(Profit),0) AS total_profit, COUNT(*) AS orders
FROM filtered_orders GROUP BY Product_Name HAVING SUM(Profit) < 0
ORDER BY total_profit ASC LIMIT 10;""",
        "Best product per category (window function)": """SELECT * FROM (
  SELECT Category, Product_Name, ROUND(SUM(Profit),0) AS profit,
         RANK() OVER (PARTITION BY Category ORDER BY SUM(Profit) DESC) AS rnk
  FROM filtered_orders GROUP BY Category, Product_Name) ranked WHERE rnk = 1;""",
        "Running total of monthly sales": """SELECT DATE_FORMAT(Order_Date, '%Y-%m') AS order_month, ROUND(SUM(Sales),0) AS sales,
       ROUND(SUM(SUM(Sales)) OVER (ORDER BY DATE_FORMAT(Order_Date, '%Y-%m')),0) AS running_total
FROM filtered_orders GROUP BY DATE_FORMAT(Order_Date, '%Y-%m') ORDER BY order_month;""",
    }
    for title, q in queries.items():
        st.subheader(title)
        st.code(q, language="sql")
        st.dataframe(run_query(q, dr[0], dr[1], tuple(regions), tuple(cats)),
                     use_container_width=True, hide_index=True)
