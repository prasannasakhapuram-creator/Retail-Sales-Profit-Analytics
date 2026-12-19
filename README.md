# Retail Sales and Profit Analytics Dashboard
 
[![Live demo](https://img.shields.io/badge/Live%20demo-Open%20dashboard-FF4B4B?logo=streamlit&logoColor=white)](https://retail-sales-profit-analytics-xvb8orpfxsrfqvwbd45yyw.streamlit.app/)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?logo=streamlit&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-Database-4479A1?logo=mysql&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-Charts-3F4F75?logo=plotly&logoColor=white)
 
**Live demo:** https://retail-sales-profit-analytics-xvb8orpfxsrfqvwbd45yyw.streamlit.app/
 
The demo runs on Streamlit Community Cloud's free tier, so the first load can take a minute if the app has been idle.
 
An interactive dashboard that shows where a retail company makes money and where it loses it. It is built on the public Superstore sales dataset (10,194 order lines, 5,111 orders, $2.33M in sales). The data is stored in MySQL, the sidebar filters run inside MySQL with SQL, and Python (Pandas, NumPy) analyses the result. The live demo reads from a cloud MySQL-compatible database (TiDB Cloud).
 
## Dashboard preview
 
### Key numbers
The banner shows the data range, the filters in use, the row count and the data source. The KPI cards update with every filter.
 
![KPI cards](screenshots/01_kpi.PNG)
 
### Filters and monthly trend
Sidebar filters for date range, region and category. The line chart shows sales and profit for every month in the selected period.
 
![Filters and monthly trend](screenshots/moyhly_trends.PNG)
 
### Profit margin by category, sales and profit by region
Green means a healthy margin and red means a weak margin. Furniture is the weak category (2.6%), while Office Supplies (17.2%) and Technology (17.4%) are healthy.
 
![Category margin and region performance](screenshots/category_region.PNG)
 
### Discount vs profit
Average profit per order for each discount level. Orders with no discount earn about $66 each, and orders with a discount above 30% lose about $106 each.
 
![Discount vs profit](screenshots/discount.PNG)
 
### SQL queries running live on MySQL
The sidebar filters are applied inside MySQL by a `WITH filtered_orders AS (...)` block, and all four queries below use it.
 
**1. Sales and profit by region (`GROUP BY`)**
 
![Sales and profit by region](screenshots/01_query.PNG)
 
**2. Top 10 loss-making products (`HAVING`)**
 
![Top 10 loss-making products](screenshots/02_query.PNG)
 
**3. Best product per category (`RANK() OVER (PARTITION BY ...)`)**
 
![Best product per category](screenshots/03_query.PNG)
 
**4. Running total of monthly sales (window function)**
 
![Running total of monthly sales](screenshots/04_query.PNG)
 
## Business problem
 
Management has thousands of order lines in a spreadsheet and cannot easily answer four questions:
 
1. Which categories and regions earn a healthy profit, and which do not?
2. Do discounts help or hurt profit?
3. How do sales and profit change over time?
4. Which products need attention first?
 
This project answers them with a dashboard that updates instantly when the date range, region or category changes.
 
## Key findings
 
| Finding | Detail |
|---|---|
| Overall performance | 12.6% profit margin ($292K profit on $2.33M sales) |
| Discounts drive losses | Orders with a discount above 20% are 13.9% of order lines but cause 89% of total losses |
| Discount impact per order | Orders with a 30%+ discount lose about $106 on average. Orders with no discount earn about $66 |
| Furniture margin | Sales of $755K, similar to the other categories, but only a 2.6% margin against about 17% for Office Supplies and Technology |
| Loss-making products | 4 of the top 10 loss-making products are tables, and 3 are printers (for example the Cubify CubeX 3D printer, down $8,880) |
| Regions | West earns the most profit ($110,799, 15.0% margin). Central has the weakest margin (7.9%) |
| Best products | Canon imageCLASS 2200 Copier (Technology, $25,200 profit) is the top product overall |
 
## Recommendations
 
- Cap discounts at 20%, starting with Furniture.
- Review the pricing of the loss-making tables and printers.
- Review the discount policy in the Central region.
 
## Features
 
- **MySQL backend.** Sidebar filters (date range, region, category) run inside MySQL with `WHERE`, so only the needed rows reach Python.
- **KPIs.** Total sales, total profit, profit margin and order count.
- **Charts.** Monthly sales and profit trend, profit margin by category, sales and profit by region, and average profit by discount band.
- **Automatic insights.** Lowest-margin category, most profitable region, share of losses caused by high discounts, and abnormal orders flagged with a NumPy z-score (above 3 standard deviations).
- **SQL tab.** Four live queries using `GROUP BY`, `HAVING`, `RANK() OVER (PARTITION BY ...)` and a running-total window function.
- **Excel export.** Summary, category, region and monthly sheets for the selected filters.
- **Clear context.** The sidebar and a banner always show the available data range and the filters currently applied.
 
## Architecture
 
```mermaid
flowchart LR
    A[superstore.csv] --> B[load_to_mysql.py<br/>clean and load]
    B --> C[(MySQL<br/>orders table)]
    C --> D[app.py<br/>SQL filters + Pandas]
    D --> E[Dashboard]
    D --> F[SQL queries tab]
    D --> G[Excel report]
```
 
## Data cleaning
 
`load_to_mysql.py` cleans the CSV once before loading it into MySQL:
 
| Issue | Handling |
|---|---|
| Duplicate rows | Removed |
| Invalid dates | Converted with `errors="coerce"`, then the rows are dropped |
| Missing discount | Filled with 0 (no discount given) |
| Missing sales or profit | Rows dropped, because money values are not guessed |
 
On this dataset the checks found no problems (10,194 rows in, 10,194 rows out). The pipeline is built to handle messy data as well. Eight columns are loaded into MySQL: Order_ID, Order_Date, Region, Category, Product_Name, Sales, Discount and Profit.
 
## Feature engineering
 
- **Month.** Order date grouped by month for the trend chart.
- **Profit Margin %.** `Profit / Sales * 100`, with a safe division when sales are 0.
- **Discount band.** Discounts grouped into 0%, 1-10%, 11-20%, 21-30% and 30%+ with `pd.cut`.
 
## Tech stack
 
| Area | Tools |
|---|---|
| Language | Python |
| Data processing | Pandas, NumPy |
| Database | MySQL, SQLAlchemy, PyMySQL (TiDB Cloud, a MySQL-compatible database, for the live demo) |
| Dashboard | Streamlit |
| Charts | Plotly |
| Reporting | OpenPyXL (Excel export) |
| Deployment | Streamlit Community Cloud |
 
## Deployment
 
The live demo is deployed on Streamlit Community Cloud from the `main` branch. Its data is stored in a free TiDB Cloud instance, which is MySQL-compatible, so the same code and SQL queries run locally and in the cloud. The database connection settings are kept in the app's secrets and are never stored in this repository.
 
## Project structure
 
```
.
├── app.py                          Streamlit dashboard
├── db.py                           MySQL connection (reads settings from secrets)
├── load_to_mysql.py                Cleans the CSV and loads it into MySQL (run once)
├── requirements.txt                Python dependencies
├── data/
│   └── superstore.csv              Source data
├── screenshots/                    Dashboard screenshots used in this README
└── .streamlit/
    └── secrets.toml.example        Connection settings template
```
 
## Run locally
 
**Requirements:** Python 3.10 or newer and MySQL 8.0 or newer (window functions are needed for the SQL tab).
 
1. Install the dependencies:
 
   ```bash
   pip install -r requirements.txt
   ```
 
2. Create the database in MySQL:
 
   ```sql
   CREATE DATABASE IF NOT EXISTS sales_db;
   ```
 
3. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and enter your MySQL host, user, password and database name (`sales_db`). This file is listed in `.gitignore` and is never uploaded.
 
4. Load the data (run once):
 
   ```bash
   python load_to_mysql.py
   ```
 
5. Start the dashboard:
 
   ```bash
   streamlit run app.py
   ```
 
## Limitations and future improvements
 
- The data is a public sample dataset and has no cost column, so the project shows that discounts are the strongest signal for losses, but not the only possible cause.
- Add sub-category, state and customer segment drill-downs.
- Add sales forecasting for the next months.
- Add a table of flagged outlier orders for review.
 
## Author
 
**Prasanna**
GitHub: [prasannasakhapuram-creator](https://github.com/prasannasakhapuram-creator)
 
