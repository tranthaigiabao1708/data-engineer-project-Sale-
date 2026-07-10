# 🛒 Olist Sales Data Lakehouse

End-to-end **ETL Pipeline** sử dụng Brazilian E-Commerce Dataset (Olist) với Medallion Architecture, triển khai trên Docker.

> **Khóa học**: Big Data Engineering — COLE  
> **Chủ đề**: End-to-end ETL Pipeline + Analytics Dashboard

---

## 📐 Kiến Trúc

```
data/                           (Thêm file mới vào đúng folder)
├── orders/          *.csv
├── order_items/     *.csv
├── order_payments/  *.csv   →  Pipeline tự nhận diện file mới
├── order_reviews/   *.csv      và chỉ load những file chưa xử lý
├── customers/       *.csv
├── products/        *.csv
├── sellers/         *.csv
├── geolocation/     *.csv
└── category_translation/ *.csv
    │
    ▼  EXTRACT (Incremental)
┌──────────┐
│  BRONZE  │  Chỉ load file MỚI → APPEND vào PostgreSQL
└────┬─────┘  Tracking qua bảng file_tracking
     │  TRANSFORM (Full Rebuild)
┌────▼─────┐
│  SILVER  │  Clean + Validate + Enrich + Star Schema
└────┬─────┘   → Xử lý NULL, outlier, chuẩn hóa, join bảng
     │  LOAD (Full Rebuild)
┌────▼─────┐
│   GOLD   │  8 bảng analytics-ready (aggregations)
└────┬─────┘
     │
┌────▼──────────────────┐
│  Streamlit Dashboard  │  7 tabs phân tích tương tác
└───────────────────────┘
```

---

## 🛠️ Technology Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Database | **PostgreSQL 15** | Bronze/Silver/Gold storage + serving |
| ETL Pipeline | **Python + Pandas** | Data processing (Extract/Transform/Load) |
| Dashboard | **Streamlit + Plotly** | Interactive analytics visualization |
| Infrastructure | **Docker Compose** | Container orchestration |

---

## 🚀 Quick Start

### Prerequisites
- **Docker Desktop** installed and running

### 1. Cấu trúc data (đã sẵn sàng)

```
data/
├── orders/              ← Đơn hàng
├── order_items/          ← Chi tiết sản phẩm
├── order_payments/       ← Thanh toán
├── order_reviews/        ← Đánh giá
├── customers/            ← Khách hàng
├── products/             ← Sản phẩm
├── sellers/              ← Người bán
├── geolocation/          ← Vị trí GPS
└── category_translation/ ← Dịch danh mục
```

> **Thêm dữ liệu mới**: Copy file CSV vào đúng folder → chạy lại pipeline → tự động cập nhật!

### 2. Start services

```bash
cd olist-sales-lakehouse

# Build and start PostgreSQL + Dashboard
docker compose up -d --build postgres dashboard
```

### 3. Run ETL Pipeline

```bash
# Chạy toàn bộ pipeline (Bronze → Silver → Gold)
docker compose run --rm etl

# Hoặc chạy từng bước:
docker compose run --rm etl python pipeline.py bronze
docker compose run --rm etl python pipeline.py silver
docker compose run --rm etl python pipeline.py gold
```

### 4. Open Dashboard

Truy cập: **http://localhost:8501**

---

## 📊 ETL Pipeline Chi Tiết

### 🔶 Bronze Layer (Extract — Incremental)
- Quét từng subfolder trong `data/` tìm file `.csv`
- So sánh với bảng `file_tracking` → chỉ load file **MỚI**
- APPEND vào PostgreSQL (không xóa data cũ)
- Thêm metadata: `_source_file`, `_loaded_at`
- Ghi nhận file đã xử lý vào `file_tracking`

> **Ví dụ**: Nếu có thêm đơn hàng tháng mới, chỉ cần copy file vào `data/orders/` rồi chạy pipeline.
> Pipeline sẽ tự skip file cũ và chỉ load file mới.

### ⬜ Silver Layer (Transform)

**Xử lý dữ liệu mất mát:**
| Vấn đề | Cách xử lý |
|--------|------------|
| `product_category_name` NULL (~610) | Thay bằng 'unknown' |
| Product dimensions NULL | Thay bằng median theo category |
| `review_comment` NULL (~58K) | Thay bằng '' (bình thường) |
| `order_delivered_*` NULL (~2,965) | Giữ nguyên (đơn chưa giao) |

**Xử lý dữ liệu bất thường:**
| Vấn đề | Cách xử lý |
|--------|------------|
| `price ≤ 0` | Loại bỏ record |
| `payment_value ≤ 0` | Loại bỏ record |
| `purchase > delivery date` | Loại bỏ (logic error) |
| `review_score` ngoài 1-5 | Set NULL |
| City names không chuẩn | Lowercase + trim |
| Geolocation duplicate | Group by zip, avg lat/lng |

**Output Star Schema:**
- `silver.fact_orders` — Fact table (orders + items + payments + reviews)
- `silver.dim_products` — Product dimension (+ translated category)
- `silver.dim_customers` — Customer dimension (+ geolocation)
- `silver.dim_sellers` — Seller dimension (+ geolocation)

### 🟡 Gold Layer (Load/Aggregate)
| Table | Description |
|-------|------------|
| `daily_sales_summary` | Revenue/orders by day |
| `monthly_revenue` | Monthly trends + growth rate |
| `category_performance` | Top categories + revenue share |
| `region_analysis` | Analysis by Brazilian state |
| `payment_analysis` | Payment method distribution |
| `seller_performance` | Top sellers metrics |
| `delivery_performance` | Delivery time by state |
| `hourly_patterns` | Order patterns by hour/day |

---

## 📊 Dashboard

7 interactive tabs:
- 📊 **Overview** — KPIs + Monthly Revenue + Daily Volume
- 🛒 **Categories** — Top categories + revenue share pie
- 🗺️ **Regions** — Orders/revenue by Brazilian state
- 💳 **Payments** — Payment method distribution
- 🚚 **Delivery** — Delivery performance + late rates
- ⏰ **Patterns** — Order heatmap (hour × day)
- ⭐ **Reviews** — Customer satisfaction analysis

---

## 🗃️ Dataset

**Brazilian E-Commerce Public Dataset by Olist**

| File | Records | Description |
|------|---------|------------|
| orders | ~99K | Order status & timestamps |
| order_items | ~113K | Product details per order |
| order_payments | ~104K | Payment transactions |
| order_reviews | ~100K | Customer reviews |
| customers | ~99K | Customer location |
| products | ~33K | Product attributes |
| sellers | ~3K | Seller info |
| geolocation | ~1M | ZIP code coordinates |
| category_translation | 71 | Category PT → EN |

Source: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

---

## 🛑 Stop & Cleanup

```bash
# Stop all services
docker compose down

# Stop and remove data volumes
docker compose down -v
```

---

## 📥 Thêm Dữ Liệu Mới (Incremental Loading)

Khi có file CSV mới (ví dụ: dữ liệu tháng mới), chỉ cần:

### Bước 1: Copy file vào đúng folder

```bash
# Ví dụ: Thêm đơn hàng tháng 4
cp orders_april_2024.csv  data/orders/

# Ví dụ: Thêm chi tiết sản phẩm tháng 4
cp order_items_april_2024.csv  data/order_items/

# Có thể thêm nhiều file cùng lúc vào nhiều folder
```

### Bước 2: Chạy lại pipeline

```bash
docker compose run --rm etl
```

### Kết quả

- 🔶 **Bronze**: Tự detect file mới → chỉ load file chưa xử lý (APPEND)
- ⬜ **Silver**: Full rebuild từ toàn bộ Bronze data (mới + cũ)
- 🟡 **Gold**: Full rebuild aggregations → Dashboard tự cập nhật

> **Lưu ý**: File CSV mới phải có **cùng cấu trúc cột** (header) với file gốc.
> Tên file có thể khác nhau — pipeline theo dõi theo tên file.

### Xem file đã xử lý

```sql
-- Kết nối PostgreSQL và truy vấn
SELECT folder_name, file_name, records_loaded, processed_at
FROM public.file_tracking
ORDER BY processed_at DESC;
```
