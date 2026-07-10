"""
==============================================================
GOLD AGGREGATION — Load: Tạo bảng analytics-ready
==============================================================
Bước cuối của ETL pipeline. Lấy dữ liệu đã clean từ Silver,
tính toán các aggregations phục vụ cho dashboard.

Output: 8 Gold tables
  1. daily_sales_summary — doanh thu/đơn hàng theo ngày
  2. monthly_revenue — xu hướng doanh thu theo tháng
  3. category_performance — hiệu suất theo danh mục sản phẩm
  4. region_analysis — phân tích theo bang
  5. payment_analysis — phân bố thanh toán
  6. seller_performance — hiệu suất người bán
  7. delivery_performance — phân tích giao hàng theo bang
  8. hourly_patterns — xu hướng đặt hàng theo giờ/ngày
==============================================================
"""

import os
import logging
from datetime import datetime
import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [GOLD] %(levelname)s — %(message)s"
)
logger = logging.getLogger(__name__)


def get_engine():
    db_url = (
        f"postgresql://{os.environ['DB_USER']}:{os.environ['DB_PASSWORD']}"
        f"@{os.environ['DB_HOST']}:{os.environ['DB_PORT']}/{os.environ['DB_NAME']}"
    )
    return create_engine(db_url)


def log_etl(engine, table_name, records_count, status, message, started_at):
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO public.etl_log (layer, table_name, records_count, status, message, started_at)
                VALUES ('gold', :table_name, :records_count, :status, :message, :started_at)
            """),
            {"table_name": table_name, "records_count": records_count,
             "status": status, "message": message, "started_at": started_at}
        )


def save_gold(engine, df, table_name, started_at):
    """Helper: truncate + insert Gold table."""
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE TABLE gold.{table_name}"))
    
    df.to_sql(table_name, engine, schema="gold",
              if_exists="append", index=False, method="multi", chunksize=5000)
    
    logger.info(f"   ✅ gold.{table_name}: {len(df):,} records")
    log_etl(engine, table_name, len(df), "SUCCESS", "Aggregated from Silver", started_at)


# ============================================================
# AGGREGATION FUNCTIONS
# ============================================================

def agg_daily_sales(engine, fact):
    """1. Doanh thu và số đơn theo ngày."""
    started_at = datetime.now()
    logger.info("📊 Aggregating daily_sales_summary...")
    
    # Chỉ lấy đơn delivered
    delivered = fact[fact["order_status"] == "delivered"].copy()
    delivered["sale_date"] = delivered["order_purchase_timestamp"].dt.date
    
    daily = (
        delivered
        .groupby("sale_date")
        .agg(
            orders_count=("order_id", "nunique"),
            total_revenue=("total_order_value", "sum"),
            total_freight=("total_freight_value", "sum"),
            avg_order_value=("total_order_value", "mean"),
            avg_items_per_order=("total_items", "mean"),
            avg_review_score=("review_score", "mean"),
        )
        .reset_index()
    )
    # Round only numeric columns (avoid rint error on mixed types)
    numeric_cols = daily.select_dtypes(include="number").columns
    daily[numeric_cols] = daily[numeric_cols].round(2)
    
    save_gold(engine, daily, "daily_sales_summary", started_at)


def agg_monthly_revenue(engine, fact):
    """2. Xu hướng doanh thu theo tháng + growth rate."""
    started_at = datetime.now()
    logger.info("📊 Aggregating monthly_revenue...")
    
    delivered = fact[fact["order_status"] == "delivered"].copy()
    delivered["year_month"] = delivered["order_purchase_timestamp"].dt.to_period("M").astype(str)
    
    monthly = (
        delivered
        .groupby("year_month")
        .agg(
            orders_count=("order_id", "nunique"),
            total_revenue=("total_order_value", "sum"),
            total_freight=("total_freight_value", "sum"),
            avg_order_value=("total_order_value", "mean"),
            unique_customers=("customer_id", "nunique"),
        )
        .reset_index()
    )
    # Round only numeric columns (avoid rint error on mixed types)
    numeric_cols = monthly.select_dtypes(include="number").columns
    monthly[numeric_cols] = monthly[numeric_cols].round(2)
    
    # Revenue growth rate (%) so với tháng trước
    # Clip giới hạn ±200% để tránh giá trị vô nghĩa khi base rất nhỏ
    # (VD: tháng 1 có 1 đơn → tháng 2 có 100 đơn = 9900% → vô nghĩa)
    monthly["revenue_growth_pct"] = (
        monthly["total_revenue"].pct_change() * 100
    ).round(2)
    
    # Tháng đầu tiên không có growth (không có tháng trước để so sánh)
    monthly["revenue_growth_pct"] = monthly["revenue_growth_pct"].fillna(0)
    
    # Clip: giới hạn trong khoảng -200% đến +200%
    # Những tháng đầu (ít data) thường có growth % rất lớn → misleading
    monthly["revenue_growth_pct"] = monthly["revenue_growth_pct"].clip(-200, 200)
    
    save_gold(engine, monthly, "monthly_revenue", started_at)


def agg_category_performance(engine, fact):
    """3. Hiệu suất theo danh mục sản phẩm."""
    started_at = datetime.now()
    logger.info("📊 Aggregating category_performance...")
    
    # Join fact với dim_products thông qua order_items
    items = pd.read_sql("SELECT * FROM bronze.order_items", engine)
    products = pd.read_sql("SELECT product_id, category_name_en FROM silver.dim_products", engine)
    
    # Items + products
    items_cat = items.merge(products, on="product_id", how="left")
    items_cat["category_name_en"] = items_cat["category_name_en"].fillna("unknown")
    
    # Items + reviews (qua orders)
    reviews = pd.read_sql(
        "SELECT order_id, review_score FROM silver.fact_orders WHERE review_score IS NOT NULL",
        engine
    )
    items_cat = items_cat.merge(reviews, on="order_id", how="left")
    
    cat_perf = (
        items_cat
        .groupby("category_name_en")
        .agg(
            orders_count=("order_id", "nunique"),
            total_revenue=("price", "sum"),
            avg_price=("price", "mean"),
            avg_review_score=("review_score", "mean"),
            total_items_sold=("order_item_id", "count"),
        )
        .reset_index()
    )
    # Round only numeric columns (avoid rint error on mixed types)
    numeric_cols = cat_perf.select_dtypes(include="number").columns
    cat_perf[numeric_cols] = cat_perf[numeric_cols].round(2)
    
    total_rev = cat_perf["total_revenue"].sum()
    cat_perf["revenue_share_pct"] = (cat_perf["total_revenue"] / total_rev * 100).round(2)
    cat_perf = cat_perf.sort_values("total_revenue", ascending=False)
    
    save_gold(engine, cat_perf, "category_performance", started_at)


def agg_region_analysis(engine, fact):
    """4. Phân tích theo bang (state)."""
    started_at = datetime.now()
    logger.info("📊 Aggregating region_analysis...")
    
    customers = pd.read_sql(
        "SELECT customer_id, customer_state FROM silver.dim_customers",
        engine
    )
    
    delivered = fact[fact["order_status"] == "delivered"].copy()
    region_data = delivered.merge(customers, on="customer_id", how="left")
    
    region = (
        region_data
        .groupby("customer_state")
        .agg(
            orders_count=("order_id", "nunique"),
            total_revenue=("total_order_value", "sum"),
            avg_order_value=("total_order_value", "mean"),
            avg_delivery_days=("delivery_days", "mean"),
            avg_review_score=("review_score", "mean"),
            unique_customers=("customer_id", "nunique"),
        )
        .reset_index()
    )
    # Round only numeric columns (avoid rint error on mixed types)
    numeric_cols = region.select_dtypes(include="number").columns
    region[numeric_cols] = region[numeric_cols].round(2)
    
    # Late delivery rate
    late_by_state = (
        region_data[region_data["is_late_delivery"].notna()]
        .groupby("customer_state")
        .agg(
            total_delivered=("is_late_delivery", "count"),
            late_count=("is_late_delivery", "sum"),
        )
        .reset_index()
    )
    late_by_state["late_delivery_pct"] = (
        late_by_state["late_count"] / late_by_state["total_delivered"] * 100
    ).round(2)
    
    region = region.merge(
        late_by_state[["customer_state", "late_delivery_pct"]],
        on="customer_state", how="left"
    )
    region["late_delivery_pct"] = region["late_delivery_pct"].fillna(0)
    
    save_gold(engine, region, "region_analysis", started_at)


def agg_payment_analysis(engine, fact):
    """5. Phân bố phương thức thanh toán."""
    started_at = datetime.now()
    logger.info("📊 Aggregating payment_analysis...")
    
    payments = pd.read_sql("SELECT * FROM bronze.order_payments", engine)
    payments = payments[payments["payment_value"] > 0]
    
    pay_agg = (
        payments
        .groupby("payment_type")
        .agg(
            transactions_count=("order_id", "count"),
            total_value=("payment_value", "sum"),
            avg_value=("payment_value", "mean"),
            avg_installments=("payment_installments", "mean"),
        )
        .reset_index()
    )
    # Round only numeric columns (avoid rint error on mixed types)
    numeric_cols = pay_agg.select_dtypes(include="number").columns
    pay_agg[numeric_cols] = pay_agg[numeric_cols].round(2)
    
    total = pay_agg["transactions_count"].sum()
    pay_agg["share_pct"] = (pay_agg["transactions_count"] / total * 100).round(2)
    
    save_gold(engine, pay_agg, "payment_analysis", started_at)


def agg_seller_performance(engine, fact):
    """6. Hiệu suất người bán (top sellers)."""
    started_at = datetime.now()
    logger.info("📊 Aggregating seller_performance...")
    
    items = pd.read_sql("SELECT * FROM bronze.order_items", engine)
    sellers = pd.read_sql("SELECT seller_id, seller_city, seller_state FROM silver.dim_sellers", engine)
    reviews = pd.read_sql("SELECT order_id, review_score FROM silver.fact_orders", engine)
    delivery = pd.read_sql("SELECT order_id, delivery_days FROM silver.fact_orders", engine)
    
    items_seller = items.merge(sellers, on="seller_id", how="left")
    items_seller = items_seller.merge(reviews, on="order_id", how="left")
    items_seller = items_seller.merge(delivery[["order_id", "delivery_days"]], on="order_id", how="left",
                                       suffixes=("", "_dup"))
    
    seller_perf = (
        items_seller
        .groupby(["seller_id", "seller_city", "seller_state"])
        .agg(
            orders_count=("order_id", "nunique"),
            total_revenue=("price", "sum"),
            avg_review_score=("review_score", "mean"),
            avg_delivery_days=("delivery_days", "mean"),
            total_items_sold=("order_item_id", "count"),
        )
        .reset_index()
    )
    # Round only numeric columns (avoid rint error on mixed types)
    numeric_cols = seller_perf.select_dtypes(include="number").columns
    seller_perf[numeric_cols] = seller_perf[numeric_cols].round(2)
    
    save_gold(engine, seller_perf, "seller_performance", started_at)


def agg_delivery_performance(engine, fact):
    """7. Phân tích giao hàng theo bang."""
    started_at = datetime.now()
    logger.info("📊 Aggregating delivery_performance...")
    
    customers = pd.read_sql(
        "SELECT customer_id, customer_state FROM silver.dim_customers", engine
    )
    
    delivered = fact[
        (fact["order_status"] == "delivered") & 
        (fact["delivery_days"].notna()) &
        (fact["delivery_days"] > 0)
    ].copy()
    
    delivered = delivered.merge(customers, on="customer_id", how="left")
    
    delivery = (
        delivered
        .groupby("customer_state")
        .agg(
            orders_count=("order_id", "nunique"),
            avg_delivery_days=("delivery_days", "mean"),
            median_delivery_days=("delivery_days", "median"),
            min_delivery_days=("delivery_days", "min"),
            max_delivery_days=("delivery_days", "max"),
        )
        .reset_index()
    )
    # Round only numeric columns (avoid rint error on mixed types)
    numeric_cols = delivery.select_dtypes(include="number").columns
    delivery[numeric_cols] = delivery[numeric_cols].round(2)
    
    # Late delivery
    late = (
        delivered[delivered["is_late_delivery"].notna()]
        .groupby("customer_state")
        .agg(
            late_delivery_count=("is_late_delivery", "sum"),
            total_with_status=("is_late_delivery", "count"),
        )
        .reset_index()
    )
    late["late_delivery_count"] = late["late_delivery_count"].astype(int)
    late["late_delivery_pct"] = (
        late["late_delivery_count"] / late["total_with_status"] * 100
    ).round(2)
    
    delivery = delivery.merge(
        late[["customer_state", "late_delivery_count", "late_delivery_pct"]],
        on="customer_state", how="left"
    )
    
    # Avg review score
    review_by_state = (
        delivered[delivered["review_score"].notna()]
        .groupby("customer_state")["review_score"]
        .mean()
        .round(2)
        .reset_index()
        .rename(columns={"review_score": "avg_review_score"})
    )
    delivery = delivery.merge(review_by_state, on="customer_state", how="left")
    
    save_gold(engine, delivery, "delivery_performance", started_at)


def agg_hourly_patterns(engine, fact):
    """8. Xu hướng đặt hàng theo giờ và ngày trong tuần."""
    started_at = datetime.now()
    logger.info("📊 Aggregating hourly_patterns...")
    
    hourly = (
        fact
        .groupby(["order_hour", "order_day_of_week"])
        .agg(
            orders_count=("order_id", "nunique"),
            avg_order_value=("total_order_value", "mean"),
        )
        .reset_index()
        .rename(columns={"order_day_of_week": "day_of_week"})
        .round(2)
    )
    
    save_gold(engine, hourly, "hourly_patterns", started_at)


# ============================================================
# MAIN
# ============================================================

def run(engine=None):
    """Entry point cho Gold aggregation."""
    logger.info("=" * 60)
    logger.info("🟡 BẮT ĐẦU GOLD AGGREGATION (Load)")
    logger.info("=" * 60)
    
    if engine is None:
        engine = get_engine()
    
    # Read fact_orders from Silver
    fact = pd.read_sql("SELECT * FROM silver.fact_orders", engine)
    fact["order_purchase_timestamp"] = pd.to_datetime(fact["order_purchase_timestamp"])
    fact["order_delivered_customer_date"] = pd.to_datetime(fact["order_delivered_customer_date"])
    fact["order_estimated_delivery_date"] = pd.to_datetime(fact["order_estimated_delivery_date"])
    
    logger.info(f"   📊 Fact orders loaded: {len(fact):,} records")
    
    # Run all aggregations
    agg_daily_sales(engine, fact)
    agg_monthly_revenue(engine, fact)
    agg_category_performance(engine, fact)
    agg_region_analysis(engine, fact)
    agg_payment_analysis(engine, fact)
    agg_seller_performance(engine, fact)
    agg_delivery_performance(engine, fact)
    agg_hourly_patterns(engine, fact)
    
    logger.info("🟡 GOLD HOÀN TẤT — 8 analytics tables created")


if __name__ == "__main__":
    run()
