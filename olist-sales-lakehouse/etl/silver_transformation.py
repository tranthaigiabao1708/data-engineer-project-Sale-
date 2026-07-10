"""
==============================================================
SILVER TRANSFORMATION — Transform: Clean + Validate + Enrich
==============================================================
Bước này lấy TOÀN BỘ dữ liệu từ Bronze (có thể từ nhiều file
CSV đã load incremental), thực hiện full rebuild Silver tables.

Silver luôn TRUNCATE + INSERT → đảm bảo kết quả sạch dù
Bronze có data từ bao nhiêu file đi nữa.

1. XỬ LÝ DỮ LIỆU MẤT MÁT (Missing Data):
   - orders.order_approved_at NULL → giữ nguyên (đơn chưa duyệt)
   - orders.order_delivered_* NULL → giữ nguyên (đơn chưa giao)
   - products.product_category_name NULL → thay bằng 'unknown'
   - products.weight/dimensions NULL → thay bằng median theo category
   - reviews.comment NULL → thay bằng '' (không bắt buộc viết)
   
2. XỬ LÝ DỮ LIỆU BẤT THƯỜNG (Outliers/Invalid):
   - price ≤ 0 → loại bỏ record
   - payment_value ≤ 0 → loại bỏ record
   - purchase_date > delivery_date → loại bỏ (logic error)
   - review_score ngoài 1-5 → loại bỏ
   - Chuẩn hóa city names (lowercase, trim)

3. ENRICHMENT (Làm giàu dữ liệu):
   - Tính delivery_days, is_late_delivery
   - Tính total_order_value
   - Extract time features: year, month, day_of_week, hour
   - Join products + category translation
   - Join customers/sellers + geolocation
   - Tính product_volume_cm3

Output: 4 Silver tables (full rebuild mỗi lần chạy)
   - silver.fact_orders (fact table)
   - silver.dim_products (dimension)  
   - silver.dim_customers (dimension)
   - silver.dim_sellers (dimension)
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
    format="%(asctime)s [SILVER] %(levelname)s — %(message)s"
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
                VALUES ('silver', :table_name, :records_count, :status, :message, :started_at)
            """),
            {"table_name": table_name, "records_count": records_count,
             "status": status, "message": message, "started_at": started_at}
        )


def read_bronze(engine, table_name):
    """
    Đọc dữ liệu từ Bronze table.
    
    Bronze có thể chứa data từ nhiều file CSV (incremental loading).
    Loại bỏ cột metadata (_source_file, _loaded_at) trước khi xử lý.
    """
    df = pd.read_sql(f"SELECT * FROM bronze.{table_name}", engine)
    # Drop metadata columns (không cần cho Silver)
    for col in ["_source_file", "_loaded_at"]:
        if col in df.columns:
            df = df.drop(columns=[col])
    return df


# ============================================================
# STEP 1: Clean & Build Dimension Tables
# ============================================================

def build_dim_products(engine):
    """
    Tạo silver.dim_products — Product dimension table.
    
    Xử lý:
    - product_category_name NULL → 'unknown'
    - Join với category_translation để có tên tiếng Anh
    - Tính product_volume_cm3
    - Thay NULL dimensions bằng median theo category
    """
    started_at = datetime.now()
    logger.info("🔧 Building dim_products...")
    
    products = read_bronze(engine, "products")
    categories = read_bronze(engine, "category_translation")
    
    initial_count = len(products)
    logger.info(f"   📊 Products raw: {initial_count:,} records")
    
    # --- XỬ LÝ MISSING ---
    
    # 1. Category name NULL → 'unknown'
    null_cat = products["product_category_name"].isna().sum()
    products["product_category_name"] = products["product_category_name"].fillna("unknown")
    logger.info(f"   🔄 product_category_name NULL: {null_cat} → filled with 'unknown'")
    
    # 2. Dimensions NULL → median theo category
    dim_cols = ["product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"]
    for col in dim_cols:
        null_count = products[col].isna().sum()
        if null_count > 0:
            # Fill với median theo category, fallback global median
            products[col] = products.groupby("product_category_name")[col].transform(
                lambda x: x.fillna(x.median())
            )
            # Global fallback cho categories không có data
            products[col] = products[col].fillna(products[col].median())
            logger.info(f"   🔄 {col} NULL: {null_count} → filled with category median")
    
    # --- ENRICHMENT ---
    
    # 3. Join với category translation
    products = products.merge(
        categories[["product_category_name", "product_category_name_english"]],
        on="product_category_name",
        how="left"
    )
    products["product_category_name_english"] = (
        products["product_category_name_english"].fillna("unknown")
    )
    
    # 4. Tính product volume
    products["product_volume_cm3"] = (
        products["product_length_cm"] * 
        products["product_height_cm"] * 
        products["product_width_cm"]
    )
    
    # --- BUILD FINAL TABLE ---
    dim_products = products[[
        "product_id", "product_category_name", "product_category_name_english",
        "product_name_lenght", "product_description_lenght", "product_photos_qty",
        "product_weight_g", "product_length_cm", "product_height_cm", 
        "product_width_cm", "product_volume_cm3"
    ]].rename(columns={
        "product_category_name": "category_name_pt",
        "product_category_name_english": "category_name_en",
        "product_name_lenght": "product_name_length",
        "product_description_lenght": "product_description_length",
    })
    
    # Deduplicate
    dim_products = dim_products.drop_duplicates(subset=["product_id"])
    
    # Save to Silver
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE silver.dim_products"))
    
    dim_products.to_sql("dim_products", engine, schema="silver",
                        if_exists="append", index=False, method="multi", chunksize=5000)
    
    logger.info(f"   ✅ dim_products: {len(dim_products):,} records saved")
    log_etl(engine, "dim_products", len(dim_products), "SUCCESS",
            f"Cleaned from {initial_count} raw records", started_at)
    
    return dim_products


def build_dim_customers(engine):
    """
    Tạo silver.dim_customers — Customer dimension table.
    
    Xử lý:
    - Chuẩn hóa city name: lowercase + strip
    - Join với geolocation (deduplicated) để có lat/lng
    """
    started_at = datetime.now()
    logger.info("🔧 Building dim_customers...")
    
    customers = read_bronze(engine, "customers")
    geolocation = read_bronze(engine, "geolocation")
    
    initial_count = len(customers)
    logger.info(f"   📊 Customers raw: {initial_count:,} records")
    
    # --- XỬ LÝ CHUẨN HÓA ---
    
    # 1. Chuẩn hóa city names
    customers["customer_city"] = (
        customers["customer_city"].str.lower().str.strip()
    )
    logger.info("   🔄 Chuẩn hóa customer_city: lowercase + strip")
    
    # 2. Deduplicate geolocation (lấy trung bình lat/lng theo zip)
    geo_dedup = (
        geolocation
        .groupby("geolocation_zip_code_prefix")
        .agg({"geolocation_lat": "mean", "geolocation_lng": "mean"})
        .reset_index()
    )
    logger.info(f"   🔄 Geolocation: {len(geolocation):,} → {len(geo_dedup):,} (deduplicated)")
    
    # 3. Join customers + geolocation
    customers["customer_zip_code_prefix"] = customers["customer_zip_code_prefix"].astype(str)
    geo_dedup["geolocation_zip_code_prefix"] = geo_dedup["geolocation_zip_code_prefix"].astype(str)
    
    dim_customers = customers.merge(
        geo_dedup,
        left_on="customer_zip_code_prefix",
        right_on="geolocation_zip_code_prefix",
        how="left"
    )
    
    # Build final
    dim_customers = dim_customers[[
        "customer_id", "customer_unique_id", "customer_zip_code_prefix",
        "customer_city", "customer_state", "geolocation_lat", "geolocation_lng"
    ]].rename(columns={
        "geolocation_lat": "customer_lat",
        "geolocation_lng": "customer_lng"
    })
    
    dim_customers = dim_customers.drop_duplicates(subset=["customer_id"])
    
    # Save
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE silver.dim_customers"))
    
    dim_customers.to_sql("dim_customers", engine, schema="silver",
                         if_exists="append", index=False, method="multi", chunksize=5000)
    
    logger.info(f"   ✅ dim_customers: {len(dim_customers):,} records saved")
    log_etl(engine, "dim_customers", len(dim_customers), "SUCCESS",
            f"Cleaned from {initial_count} raw records", started_at)
    
    return dim_customers


def build_dim_sellers(engine):
    """
    Tạo silver.dim_sellers — Seller dimension table.
    
    Xử lý:
    - Chuẩn hóa city name: lowercase + strip
    - Join với geolocation
    """
    started_at = datetime.now()
    logger.info("🔧 Building dim_sellers...")
    
    sellers = read_bronze(engine, "sellers")
    geolocation = read_bronze(engine, "geolocation")
    
    initial_count = len(sellers)
    
    # Chuẩn hóa
    sellers["seller_city"] = sellers["seller_city"].str.lower().str.strip()
    
    # Geolocation (deduplicated)
    geo_dedup = (
        geolocation
        .groupby("geolocation_zip_code_prefix")
        .agg({"geolocation_lat": "mean", "geolocation_lng": "mean"})
        .reset_index()
    )
    
    sellers["seller_zip_code_prefix"] = sellers["seller_zip_code_prefix"].astype(str)
    geo_dedup["geolocation_zip_code_prefix"] = geo_dedup["geolocation_zip_code_prefix"].astype(str)
    
    dim_sellers = sellers.merge(
        geo_dedup,
        left_on="seller_zip_code_prefix",
        right_on="geolocation_zip_code_prefix",
        how="left"
    )[[
        "seller_id", "seller_zip_code_prefix", "seller_city", "seller_state",
        "geolocation_lat", "geolocation_lng"
    ]].rename(columns={
        "geolocation_lat": "seller_lat",
        "geolocation_lng": "seller_lng"
    })
    
    dim_sellers = dim_sellers.drop_duplicates(subset=["seller_id"])
    
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE silver.dim_sellers"))
    
    dim_sellers.to_sql("dim_sellers", engine, schema="silver",
                       if_exists="append", index=False, method="multi", chunksize=5000)
    
    logger.info(f"   ✅ dim_sellers: {len(dim_sellers):,} records saved")
    log_etl(engine, "dim_sellers", len(dim_sellers), "SUCCESS",
            f"Cleaned from {initial_count} raw records", started_at)
    
    return dim_sellers


# ============================================================
# STEP 2: Build Fact Table
# ============================================================

def build_fact_orders(engine):
    """
    Tạo silver.fact_orders — Bảng fact chính.
    
    Xử lý Missing Data:
    - order_approved_at NULL → giữ nguyên (đơn chưa approve)
    - order_delivered_* NULL → giữ nguyên (đơn chưa giao)
    - delivery_days sẽ NULL nếu chưa giao → bình thường
    
    Xử lý Dữ Liệu Bất Thường:
    - price ≤ 0 → loại bỏ order_items record
    - purchase_timestamp > delivered_customer_date → loại bỏ
    - review_score ngoài 1-5 → set NULL
    
    Enrichment:
    - delivery_days = delivered_customer_date - purchase_timestamp
    - estimated_delivery_days = estimated - purchase
    - is_late_delivery = delivered > estimated
    - total_product_value, total_freight_value, total_order_value
    - Time features: year, month, day_of_week, hour
    """
    started_at = datetime.now()
    logger.info("🔧 Building fact_orders...")
    
    orders = read_bronze(engine, "orders")
    items = read_bronze(engine, "order_items")
    payments = read_bronze(engine, "order_payments")
    reviews = read_bronze(engine, "order_reviews")
    
    logger.info(f"   📊 Orders raw: {len(orders):,}")
    logger.info(f"   📊 Items raw: {len(items):,}")
    logger.info(f"   📊 Payments raw: {len(payments):,}")
    logger.info(f"   📊 Reviews raw: {len(reviews):,}")
    
    # ============================================================
    # XỬ LÝ ORDERS
    # ============================================================
    
    # Parse timestamps
    ts_cols = [
        "order_purchase_timestamp", "order_approved_at",
        "order_delivered_carrier_date", "order_delivered_customer_date",
        "order_estimated_delivery_date"
    ]
    for col in ts_cols:
        orders[col] = pd.to_datetime(orders[col], errors="coerce")
    
    # Loại bỏ: purchase_date > delivery_date (logic error)
    invalid_dates = (
        orders["order_delivered_customer_date"].notna() &
        (orders["order_purchase_timestamp"] > orders["order_delivered_customer_date"])
    )
    invalid_count = invalid_dates.sum()
    orders = orders[~invalid_dates]
    logger.info(f"   🗑️  Loại bỏ {invalid_count} orders có purchase > delivery date")
    
    # ============================================================
    # XỬ LÝ ORDER ITEMS
    # ============================================================
    
    # Loại bỏ price ≤ 0
    invalid_price = items["price"] <= 0
    invalid_price_count = invalid_price.sum()
    items = items[~invalid_price]
    logger.info(f"   🗑️  Loại bỏ {invalid_price_count} items có price ≤ 0")
    
    # Aggregate items per order
    items_agg = (
        items
        .groupby("order_id")
        .agg(
            total_items=("order_item_id", "count"),
            total_product_value=("price", "sum"),
            total_freight_value=("freight_value", "sum"),
        )
        .reset_index()
    )
    items_agg["total_order_value"] = (
        items_agg["total_product_value"] + items_agg["total_freight_value"]
    )
    
    # ============================================================
    # XỬ LÝ PAYMENTS
    # ============================================================
    
    # Loại bỏ payment_value ≤ 0
    invalid_pay = payments["payment_value"] <= 0
    invalid_pay_count = invalid_pay.sum()
    payments = payments[~invalid_pay]
    logger.info(f"   🗑️  Loại bỏ {invalid_pay_count} payments có value ≤ 0")
    
    # Lấy payment chính (sequential = 1, hoặc giá trị lớn nhất)
    payments_main = (
        payments
        .sort_values(["order_id", "payment_value"], ascending=[True, False])
        .drop_duplicates(subset=["order_id"], keep="first")
        [["order_id", "payment_type", "payment_installments"]]
    )
    
    # ============================================================
    # XỬ LÝ REVIEWS
    # ============================================================
    
    # Review score ngoài 1-5 → NULL
    reviews["review_score"] = reviews["review_score"].where(
        reviews["review_score"].between(1, 5)
    )
    
    # Lấy 1 review per order (có thể duplicate)
    reviews_main = (
        reviews
        .drop_duplicates(subset=["order_id"], keep="first")
        [["order_id", "review_score"]]
    )
    
    # ============================================================
    # JOIN & ENRICHMENT
    # ============================================================
    
    fact = orders[["order_id", "customer_id", "order_status"] + ts_cols].copy()
    
    # Join items aggregated
    fact = fact.merge(items_agg, on="order_id", how="left")
    
    # Join payments
    fact = fact.merge(payments_main, on="order_id", how="left")
    
    # Join reviews
    fact = fact.merge(reviews_main, on="order_id", how="left")
    
    # --- COMPUTED COLUMNS ---
    
    # Time features
    fact["order_year"] = fact["order_purchase_timestamp"].dt.year
    fact["order_month"] = fact["order_purchase_timestamp"].dt.month
    fact["order_day_of_week"] = fact["order_purchase_timestamp"].dt.dayofweek  # 0=Mon
    fact["order_hour"] = fact["order_purchase_timestamp"].dt.hour
    
    # Delivery metrics
    fact["delivery_days"] = (
        (fact["order_delivered_customer_date"] - fact["order_purchase_timestamp"])
        .dt.total_seconds() / 86400
    ).round(2)
    
    fact["estimated_delivery_days"] = (
        (fact["order_estimated_delivery_date"] - fact["order_purchase_timestamp"])
        .dt.total_seconds() / 86400
    ).round(2)
    
    fact["is_late_delivery"] = (
        fact["order_delivered_customer_date"] > fact["order_estimated_delivery_date"]
    )
    # NULL nếu chưa giao
    fact.loc[fact["order_delivered_customer_date"].isna(), "is_late_delivery"] = None
    
    # Fill NaN cho numeric columns (orders không có items)
    for col in ["total_items", "total_product_value", "total_freight_value", "total_order_value"]:
        fact[col] = fact[col].fillna(0)
    
    fact["total_items"] = fact["total_items"].astype(int)
    
    # Log summary
    logger.info(f"   📊 Fact orders summary:")
    logger.info(f"      Total orders: {len(fact):,}")
    logger.info(f"      With items: {(fact['total_items'] > 0).sum():,}")
    logger.info(f"      Delivered: {fact['order_delivered_customer_date'].notna().sum():,}")
    logger.info(f"      Late deliveries: {(fact['is_late_delivery'] == True).sum():,}")
    logger.info(f"      Avg delivery days: {fact['delivery_days'].mean():.1f}")
    logger.info(f"      Avg order value: {fact['total_order_value'].mean():.2f} BRL")
    
    # Save
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE silver.fact_orders"))
    
    fact.to_sql("fact_orders", engine, schema="silver",
                if_exists="append", index=False, method="multi", chunksize=5000)
    
    logger.info(f"   ✅ fact_orders: {len(fact):,} records saved")
    log_etl(engine, "fact_orders", len(fact), "SUCCESS",
            f"Built from orders+items+payments+reviews", started_at)
    
    return fact


# ============================================================
# MAIN
# ============================================================

def run(engine=None):
    """Entry point cho Silver transformation."""
    logger.info("=" * 60)
    logger.info("⬜ BẮT ĐẦU SILVER TRANSFORMATION (Transform)")
    logger.info("=" * 60)
    
    if engine is None:
        engine = get_engine()
    
    # Build dimensions first
    build_dim_products(engine)
    build_dim_customers(engine)
    build_dim_sellers(engine)
    
    # Then build fact table
    build_fact_orders(engine)
    
    logger.info("⬜ SILVER HOÀN TẤT")


if __name__ == "__main__":
    run()
