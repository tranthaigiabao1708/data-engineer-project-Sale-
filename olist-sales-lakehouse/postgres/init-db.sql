-- ============================================================
-- Olist Sales Lakehouse — Database Initialization
-- Creates Bronze, Silver, Gold schemas with all tables
-- ============================================================

-- ============================================================
-- BRONZE SCHEMA — Raw data (giữ nguyên từ CSV)
-- ============================================================
CREATE SCHEMA IF NOT EXISTS bronze;

-- Orders (bảng chính)
CREATE TABLE bronze.orders (
    order_id VARCHAR(50),
    customer_id VARCHAR(50),
    order_status VARCHAR(20),
    order_purchase_timestamp TIMESTAMP,
    order_approved_at TIMESTAMP,
    order_delivered_carrier_date TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP,
    _source_file VARCHAR(100),
    _loaded_at TIMESTAMP DEFAULT NOW()
);

-- Order Items (chi tiết sản phẩm trong đơn)
CREATE TABLE bronze.order_items (
    order_id VARCHAR(50),
    order_item_id INTEGER,
    product_id VARCHAR(50),
    seller_id VARCHAR(50),
    shipping_limit_date TIMESTAMP,
    price NUMERIC(10,2),
    freight_value NUMERIC(10,2),
    _source_file VARCHAR(100),
    _loaded_at TIMESTAMP DEFAULT NOW()
);

-- Order Payments (thanh toán)
CREATE TABLE bronze.order_payments (
    order_id VARCHAR(50),
    payment_sequential INTEGER,
    payment_type VARCHAR(30),
    payment_installments INTEGER,
    payment_value NUMERIC(10,2),
    _source_file VARCHAR(100),
    _loaded_at TIMESTAMP DEFAULT NOW()
);

-- Order Reviews (đánh giá)
CREATE TABLE bronze.order_reviews (
    review_id VARCHAR(50),
    order_id VARCHAR(50),
    review_score INTEGER,
    review_comment_title TEXT,
    review_comment_message TEXT,
    review_creation_date TIMESTAMP,
    review_answer_timestamp TIMESTAMP,
    _source_file VARCHAR(100),
    _loaded_at TIMESTAMP DEFAULT NOW()
);

-- Customers (khách hàng)
CREATE TABLE bronze.customers (
    customer_id VARCHAR(50),
    customer_unique_id VARCHAR(50),
    customer_zip_code_prefix VARCHAR(10),
    customer_city VARCHAR(100),
    customer_state VARCHAR(5),
    _source_file VARCHAR(100),
    _loaded_at TIMESTAMP DEFAULT NOW()
);

-- Products (sản phẩm)
CREATE TABLE bronze.products (
    product_id VARCHAR(50),
    product_category_name VARCHAR(100),
    product_name_lenght INTEGER,
    product_description_lenght INTEGER,
    product_photos_qty INTEGER,
    product_weight_g NUMERIC(10,2),
    product_length_cm NUMERIC(10,2),
    product_height_cm NUMERIC(10,2),
    product_width_cm NUMERIC(10,2),
    _source_file VARCHAR(100),
    _loaded_at TIMESTAMP DEFAULT NOW()
);

-- Sellers (người bán)
CREATE TABLE bronze.sellers (
    seller_id VARCHAR(50),
    seller_zip_code_prefix VARCHAR(10),
    seller_city VARCHAR(100),
    seller_state VARCHAR(5),
    _source_file VARCHAR(100),
    _loaded_at TIMESTAMP DEFAULT NOW()
);

-- Geolocation (vị trí)
CREATE TABLE bronze.geolocation (
    geolocation_zip_code_prefix VARCHAR(10),
    geolocation_lat NUMERIC(12,8),
    geolocation_lng NUMERIC(12,8),
    geolocation_city VARCHAR(100),
    geolocation_state VARCHAR(5),
    _source_file VARCHAR(100),
    _loaded_at TIMESTAMP DEFAULT NOW()
);

-- Category Translation (dịch danh mục)
CREATE TABLE bronze.category_translation (
    product_category_name VARCHAR(100),
    product_category_name_english VARCHAR(100),
    _source_file VARCHAR(100),
    _loaded_at TIMESTAMP DEFAULT NOW()
);


-- ============================================================
-- SILVER SCHEMA — Cleaned & Enriched data
-- ============================================================
CREATE SCHEMA IF NOT EXISTS silver;

-- Fact table: orders joined with items, payments, reviews
CREATE TABLE silver.fact_orders (
    order_id VARCHAR(50),
    customer_id VARCHAR(50),
    order_status VARCHAR(20),
    order_purchase_timestamp TIMESTAMP,
    order_approved_at TIMESTAMP,
    order_delivered_carrier_date TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP,
    -- Computed columns
    order_year INTEGER,
    order_month INTEGER,
    order_day_of_week INTEGER,
    order_hour INTEGER,
    delivery_days NUMERIC(10,2),
    estimated_delivery_days NUMERIC(10,2),
    is_late_delivery BOOLEAN,
    -- Aggregated from items
    total_items INTEGER,
    total_product_value NUMERIC(12,2),
    total_freight_value NUMERIC(12,2),
    total_order_value NUMERIC(12,2),
    -- From payments
    payment_type VARCHAR(30),
    payment_installments INTEGER,
    -- From reviews
    review_score INTEGER,
    -- Timestamps
    _processed_at TIMESTAMP DEFAULT NOW()
);

-- Dimension: Products (cleaned + translated category)
CREATE TABLE silver.dim_products (
    product_id VARCHAR(50) PRIMARY KEY,
    category_name_pt VARCHAR(100),
    category_name_en VARCHAR(100),
    product_name_length INTEGER,
    product_description_length INTEGER,
    product_photos_qty INTEGER,
    product_weight_g NUMERIC(10,2),
    product_length_cm NUMERIC(10,2),
    product_height_cm NUMERIC(10,2),
    product_width_cm NUMERIC(10,2),
    product_volume_cm3 NUMERIC(14,2),
    _processed_at TIMESTAMP DEFAULT NOW()
);

-- Dimension: Customers (cleaned + geo)
CREATE TABLE silver.dim_customers (
    customer_id VARCHAR(50) PRIMARY KEY,
    customer_unique_id VARCHAR(50),
    customer_zip_code_prefix VARCHAR(10),
    customer_city VARCHAR(100),
    customer_state VARCHAR(5),
    customer_lat NUMERIC(12,8),
    customer_lng NUMERIC(12,8),
    _processed_at TIMESTAMP DEFAULT NOW()
);

-- Dimension: Sellers (cleaned + geo)
CREATE TABLE silver.dim_sellers (
    seller_id VARCHAR(50) PRIMARY KEY,
    seller_zip_code_prefix VARCHAR(10),
    seller_city VARCHAR(100),
    seller_state VARCHAR(5),
    seller_lat NUMERIC(12,8),
    seller_lng NUMERIC(12,8),
    _processed_at TIMESTAMP DEFAULT NOW()
);


-- ============================================================
-- GOLD SCHEMA — Analytics-ready aggregated tables
-- ============================================================
CREATE SCHEMA IF NOT EXISTS gold;

-- Daily sales summary
CREATE TABLE gold.daily_sales_summary (
    sale_date DATE PRIMARY KEY,
    orders_count INTEGER,
    total_revenue NUMERIC(14,2),
    total_freight NUMERIC(14,2),
    avg_order_value NUMERIC(10,2),
    avg_items_per_order NUMERIC(6,2),
    avg_review_score NUMERIC(4,2)
);

-- Monthly revenue trends
CREATE TABLE gold.monthly_revenue (
    year_month VARCHAR(7) PRIMARY KEY,
    orders_count INTEGER,
    total_revenue NUMERIC(14,2),
    total_freight NUMERIC(14,2),
    avg_order_value NUMERIC(10,2),
    unique_customers INTEGER,
    revenue_growth_pct NUMERIC(8,2)
);

-- Category performance
CREATE TABLE gold.category_performance (
    category_name_en VARCHAR(100) PRIMARY KEY,
    orders_count INTEGER,
    total_revenue NUMERIC(14,2),
    avg_price NUMERIC(10,2),
    avg_review_score NUMERIC(4,2),
    total_items_sold INTEGER,
    revenue_share_pct NUMERIC(6,2)
);

-- Region analysis (by state)
CREATE TABLE gold.region_analysis (
    customer_state VARCHAR(5) PRIMARY KEY,
    orders_count INTEGER,
    total_revenue NUMERIC(14,2),
    avg_order_value NUMERIC(10,2),
    avg_delivery_days NUMERIC(6,2),
    late_delivery_pct NUMERIC(6,2),
    avg_review_score NUMERIC(4,2),
    unique_customers INTEGER
);

-- Payment analysis
CREATE TABLE gold.payment_analysis (
    payment_type VARCHAR(30) PRIMARY KEY,
    transactions_count INTEGER,
    total_value NUMERIC(14,2),
    avg_value NUMERIC(10,2),
    avg_installments NUMERIC(4,2),
    share_pct NUMERIC(6,2)
);

-- Seller performance
CREATE TABLE gold.seller_performance (
    seller_id VARCHAR(50),
    seller_city VARCHAR(100),
    seller_state VARCHAR(5),
    orders_count INTEGER,
    total_revenue NUMERIC(14,2),
    avg_review_score NUMERIC(4,2),
    avg_delivery_days NUMERIC(6,2),
    total_items_sold INTEGER
);

-- Delivery performance (by state)
CREATE TABLE gold.delivery_performance (
    customer_state VARCHAR(5) PRIMARY KEY,
    orders_count INTEGER,
    avg_delivery_days NUMERIC(6,2),
    median_delivery_days NUMERIC(6,2),
    min_delivery_days NUMERIC(6,2),
    max_delivery_days NUMERIC(6,2),
    late_delivery_count INTEGER,
    late_delivery_pct NUMERIC(6,2),
    avg_review_score NUMERIC(4,2)
);

-- Hourly order patterns
CREATE TABLE gold.hourly_patterns (
    order_hour INTEGER,
    day_of_week INTEGER,
    orders_count INTEGER,
    avg_order_value NUMERIC(10,2),
    PRIMARY KEY (order_hour, day_of_week)
);

-- ============================================================
-- ETL Log table — tracking pipeline runs
-- ============================================================
CREATE TABLE public.etl_log (
    id SERIAL PRIMARY KEY,
    layer VARCHAR(10),
    table_name VARCHAR(100),
    records_count INTEGER,
    status VARCHAR(20),
    message TEXT,
    started_at TIMESTAMP,
    completed_at TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- File Tracking — theo dõi file đã xử lý (incremental loading)
-- ============================================================
-- Mỗi khi Bronze ingestion load 1 file CSV, nó ghi lại vào đây.
-- Lần chạy tiếp theo, pipeline sẽ skip các file đã xử lý,
-- chỉ load những file mới được thêm vào.
CREATE TABLE public.file_tracking (
    id SERIAL PRIMARY KEY,
    folder_name VARCHAR(50) NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    file_size_bytes BIGINT,
    records_loaded INTEGER,
    status VARCHAR(20) DEFAULT 'SUCCESS',
    processed_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(folder_name, file_name)
);
