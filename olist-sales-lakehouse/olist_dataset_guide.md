# 📦 Hướng dẫn sử dụng Brazilian E-Commerce Dataset (Olist)

> **Nguồn**: [Kaggle — Brazilian E-Commerce by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)  
> **Dung lượng**: ~45 MB (zip) — 100,000 đơn hàng từ 2016–2018  
> **License**: CC BY-NC-SA 4.0  
> **Lượt download**: 568,000+

---

## 1. Cách tải dataset

### Cách 1: Tải trực tiếp từ Kaggle (Giao diện web)
1. Truy cập https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
2. Đăng nhập/đăng ký tài khoản Kaggle (miễn phí)
3. Nhấn nút **Download** (góc trên bên phải)
4. File tải về: `archive.zip` (~45 MB)
5. Giải nén → được **9 file CSV**

### Cách 2: Dùng Kaggle API (dòng lệnh)
```bash
# Cài Kaggle CLI
pip install kaggle

# Cấu hình API key (tải từ kaggle.com → Settings → API → Create New Token)
# Copy file kaggle.json vào ~/.kaggle/

# Tải dataset
kaggle datasets download -d olistbr/brazilian-ecommerce

# Giải nén
unzip brazilian-ecommerce.zip -d olist_data/
```

### Cách 3: Dùng trực tiếp trên Kaggle Notebook
- Vào Kaggle → New Notebook → Add Data → Search "olistbr/brazilian-ecommerce"
- Data tự động mount tại `/kaggle/input/brazilian-ecommerce/`

---

## 2. Cấu trúc Dataset (9 file CSV)

Sau khi giải nén, bạn sẽ có các file sau:

| # | File CSV | Mô tả | Số dòng (ước tính) |
|---|---------|--------|---------------------|
| 1 | `olist_orders_dataset.csv` | Đơn hàng (bảng chính) | ~100,000 |
| 2 | `olist_order_items_dataset.csv` | Chi tiết sản phẩm trong đơn | ~113,000 |
| 3 | `olist_order_payments_dataset.csv` | Thông tin thanh toán | ~104,000 |
| 4 | `olist_order_reviews_dataset.csv` | Đánh giá của khách hàng | ~100,000 |
| 5 | `olist_customers_dataset.csv` | Thông tin khách hàng | ~99,000 |
| 6 | `olist_products_dataset.csv` | Thông tin sản phẩm | ~33,000 |
| 7 | `olist_sellers_dataset.csv` | Thông tin người bán | ~3,100 |
| 8 | `olist_geolocation_dataset.csv` | Tọa độ GPS theo zip code | ~1,000,000 |
| 9 | `product_category_name_translation.csv` | Dịch tên danh mục (PT → EN) | ~71 |

---

## 3. Sơ đồ quan hệ giữa các bảng (Data Schema)

```
                        ┌──────────────────────┐
                        │      CUSTOMERS       │
                        │ (olist_customers)     │
                        │ PK: customer_id      │
                        │ FK: zip_code_prefix  │──────┐
                        └──────────┬───────────┘      │
                                   │ customer_id      │
                                   │                  │
┌──────────────────────┐  order_id ▼                  │     ┌──────────────────────┐
│    ORDER_REVIEWS     │◄─────────┌──────────────────┐│     │    GEOLOCATION       │
│ (olist_reviews)      │          │      ORDERS      ││     │ (olist_geolocation)  │
│ PK: review_id        │          │ (olist_orders)   ││     │ PK: zip_code_prefix  │
│ FK: order_id         │          │ PK: order_id     │◄────►│ lat, lng, city,      │
└──────────────────────┘          │ FK: customer_id  ││     │ state                │
                                  └──────┬───────────┘│     └──────────────────────┘
                         ┌───────────────┼────────┐   │
                order_id │          order_id      │   │
                         ▼                        ▼   │
              ┌──────────────────┐  ┌──────────────────────┐
              │  ORDER_PAYMENTS  │  │    ORDER_ITEMS       │
              │ (olist_payments) │  │ (olist_order_items)  │
              │ FK: order_id     │  │ FK: order_id         │
              │ payment_type     │  │ FK: product_id       │
              │ payment_value    │  │ FK: seller_id        │
              └──────────────────┘  │ price, freight_value │
                                    └───────┬──────┬───────┘
                                product_id  │      │ seller_id
                                            ▼      ▼
                                ┌────────────────┐ ┌──────────────────────┐
                                │   PRODUCTS     │ │      SELLERS         │
                                │ (olist_prod.)  │ │ (olist_sellers)      │
                                │ PK: product_id │ │ PK: seller_id        │
                                │ FK: category   │ │ FK: zip_code_prefix  │──┐
                                └───────┬────────┘ └──────────────────────┘  │
                                        │ category_name                      │
                                        ▼                                    │
                              ┌────────────────────────┐                     │
                              │  CATEGORY_TRANSLATION  │     ┌───────────────┘
                              │ PK: category_name (PT) │     │ Sellers cũng join
                              │ category_name (EN)     │     │ với GEOLOCATION
                              └────────────────────────┘     │ qua zip_code_prefix
                                                             ▼
                                                     (xem GEOLOCATION ở trên)
```

**Quan hệ giữa các bảng:**

| Bảng nguồn | → Khóa nối | → Bảng đích | Quan hệ |
|------------|-----------|------------|---------|
| ORDERS | `order_id` | ORDER_ITEMS | 1 đơn → nhiều items |
| ORDERS | `order_id` | ORDER_PAYMENTS | 1 đơn → nhiều payments |
| ORDERS | `order_id` | ORDER_REVIEWS | 1 đơn → 1 review |
| ORDERS | `customer_id` | CUSTOMERS | nhiều đơn → 1 khách |
| ORDER_ITEMS | `product_id` | PRODUCTS | nhiều items → 1 sản phẩm |
| ORDER_ITEMS | `seller_id` | SELLERS | nhiều items → 1 seller |
| CUSTOMERS | `zip_code_prefix` | GEOLOCATION | 1 khách → 1 tọa độ GPS |
| SELLERS | `zip_code_prefix` | GEOLOCATION | 1 seller → 1 tọa độ GPS |
| PRODUCTS | `category_name` | CATEGORY_TRANSLATION | 1 SP → 1 bản dịch |

**Chi tiết cột từng bảng:**

| Bảng | Cột | Kiểu | Vai trò |
|------|-----|------|---------|
| **ORDERS** | `order_id` | string | PK |
| | `customer_id` | string | FK → CUSTOMERS |
| | `order_status` | string | delivered/shipped/canceled |
| | `order_purchase_timestamp` | datetime | Thời điểm đặt |
| | `order_approved_at` | datetime | Thời điểm duyệt |
| | `order_delivered_carrier_date` | datetime | Giao cho shipper |
| | `order_delivered_customer_date` | datetime | Khách nhận hàng |
| | `order_estimated_delivery_date` | datetime | Ngày giao dự kiến |
| **ORDER_ITEMS** | `order_id` | string | FK → ORDERS |
| | `order_item_id` | int | Thứ tự item (1,2,3...) |
| | `product_id` | string | FK → PRODUCTS |
| | `seller_id` | string | FK → SELLERS |
| | `shipping_limit_date` | datetime | Hạn gửi hàng |
| | `price` | float | Giá sản phẩm (BRL) |
| | `freight_value` | float | Phí ship (BRL) |
| **ORDER_PAYMENTS** | `order_id` | string | FK → ORDERS |
| | `payment_sequential` | int | Thứ tự thanh toán |
| | `payment_type` | string | credit_card/boleto/voucher |
| | `payment_installments` | int | Số lần trả góp |
| | `payment_value` | float | Số tiền (BRL) |
| **ORDER_REVIEWS** | `review_id` | string | PK |
| | `order_id` | string | FK → ORDERS |
| | `review_score` | int | Điểm 1-5 |
| | `review_comment_title` | string | Tiêu đề |
| | `review_comment_message` | string | Nội dung |
| **CUSTOMERS** | `customer_id` | string | PK |
| | `customer_unique_id` | string | ID thực (1 người = nhiều customer_id) |
| | `customer_zip_code_prefix` | int | FK → GEOLOCATION |
| | `customer_city` | string | Thành phố |
| | `customer_state` | string | Bang (SP, RJ, MG...) |
| **PRODUCTS** | `product_id` | string | PK |
| | `product_category_name` | string | FK → CATEGORY_TRANSLATION |
| | `product_name_lenght` | int | Độ dài tên SP |
| | `product_description_lenght` | int | Độ dài mô tả |
| | `product_photos_qty` | int | Số ảnh |
| | `product_weight_g` | float | Cân nặng (gram) |
| | `product_length_cm` | float | Dài (cm) |
| | `product_height_cm` | float | Cao (cm) |
| | `product_width_cm` | float | Rộng (cm) |
| **SELLERS** | `seller_id` | string | PK |
| | `seller_zip_code_prefix` | int | FK → GEOLOCATION |
| | `seller_city` | string | Thành phố |
| | `seller_state` | string | Bang |
| **GEOLOCATION** | `geolocation_zip_code_prefix` | int | PK |
| | `geolocation_lat` | float | Vĩ độ |
| | `geolocation_lng` | float | Kinh độ |
| | `geolocation_city` | string | Thành phố |
| | `geolocation_state` | string | Bang |
| **CATEGORY_TRANSLATION** | `product_category_name` | string | PK (tiếng BĐN) |
| | `product_category_name_english` | string | Tên tiếng Anh |

---

## 4. Giải thích chi tiết từng bảng

### 📋 `olist_orders_dataset.csv` — Bảng chính (Đơn hàng)
| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `order_id` | string | ID đơn hàng (PK) |
| `customer_id` | string | ID khách hàng (FK) |
| `order_status` | string | Trạng thái: `delivered`, `shipped`, `canceled`, `processing`, ... |
| `order_purchase_timestamp` | datetime | Thời điểm đặt hàng |
| `order_approved_at` | datetime | Thời điểm duyệt thanh toán |
| `order_delivered_carrier_date` | datetime | Thời điểm giao cho vận chuyển |
| `order_delivered_customer_date` | datetime | Thời điểm khách nhận hàng |
| `order_estimated_delivery_date` | datetime | Ngày giao dự kiến |

### 🛒 `olist_order_items_dataset.csv` — Chi tiết sản phẩm
| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `order_id` | string | FK → orders |
| `order_item_id` | int | Thứ tự item trong đơn (1, 2, 3...) |
| `product_id` | string | FK → products |
| `seller_id` | string | FK → sellers |
| `shipping_limit_date` | datetime | Hạn chót gửi hàng |
| `price` | float | Giá sản phẩm (BRL) |
| `freight_value` | float | Phí vận chuyển (BRL) |

> [!NOTE]
> Một đơn hàng có thể có **nhiều items**, mỗi item có thể do **seller khác nhau** giao.

### 💳 `olist_order_payments_dataset.csv` — Thanh toán
| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `order_id` | string | FK → orders |
| `payment_sequential` | int | Thứ tự thanh toán (1 đơn có thể trả nhiều lần) |
| `payment_type` | string | `credit_card`, `boleto`, `voucher`, `debit_card` |
| `payment_installments` | int | Số lần trả góp |
| `payment_value` | float | Số tiền thanh toán (BRL) |

### ⭐ `olist_order_reviews_dataset.csv` — Đánh giá
| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `review_id` | string | ID đánh giá |
| `order_id` | string | FK → orders |
| `review_score` | int | Điểm đánh giá (1–5) |
| `review_comment_title` | string | Tiêu đề nhận xét |
| `review_comment_message` | string | Nội dung nhận xét |

---

## 5. Ví dụ code Python đọc và sử dụng data

### 5.1 Đọc tất cả các bảng
```python
import pandas as pd

# Đường dẫn đến thư mục giải nén
DATA_DIR = "olist_data/"

# Đọc tất cả các bảng
orders = pd.read_csv(f"{DATA_DIR}olist_orders_dataset.csv")
items = pd.read_csv(f"{DATA_DIR}olist_order_items_dataset.csv")
payments = pd.read_csv(f"{DATA_DIR}olist_order_payments_dataset.csv")
reviews = pd.read_csv(f"{DATA_DIR}olist_order_reviews_dataset.csv")
customers = pd.read_csv(f"{DATA_DIR}olist_customers_dataset.csv")
products = pd.read_csv(f"{DATA_DIR}olist_products_dataset.csv")
sellers = pd.read_csv(f"{DATA_DIR}olist_sellers_dataset.csv")
geolocation = pd.read_csv(f"{DATA_DIR}olist_geolocation_dataset.csv")
categories = pd.read_csv(f"{DATA_DIR}product_category_name_translation.csv")

print(f"Orders: {orders.shape}")
print(f"Items: {items.shape}")
print(f"Payments: {payments.shape}")
```

### 5.2 Join các bảng để phân tích
```python
# Join orders + items + products + categories
df = (
    orders
    .merge(items, on="order_id", how="left")
    .merge(products, on="product_id", how="left")
    .merge(categories, on="product_category_name", how="left")
    .merge(customers, on="customer_id", how="left")
    .merge(payments, on="order_id", how="left")
)

print(f"Dataset tổng hợp: {df.shape}")
print(df.head())
```

### 5.3 Phân tích cơ bản
```python
# Convert datetime
orders['order_purchase_timestamp'] = pd.to_datetime(orders['order_purchase_timestamp'])

# Doanh thu theo tháng
monthly_revenue = (
    items
    .merge(orders[['order_id', 'order_purchase_timestamp']], on='order_id')
    .assign(month=lambda x: x['order_purchase_timestamp'].dt.to_period('M'))
    .groupby('month')['price']
    .sum()
)
print(monthly_revenue)

# Top 10 danh mục sản phẩm bán chạy
top_categories = (
    items
    .merge(products[['product_id', 'product_category_name']], on='product_id')
    .merge(categories, on='product_category_name')
    .groupby('product_category_name_english')['order_id']
    .count()
    .nlargest(10)
)
print(top_categories)

# Phân bố phương thức thanh toán
print(payments['payment_type'].value_counts())

# Phân bố điểm đánh giá
print(reviews['review_score'].value_counts().sort_index())
```

---

## 6. Lưu ý quan trọng

> [!IMPORTANT]
> - **Đơn vị tiền tệ**: Brazilian Real (BRL), không phải USD hay VNĐ
> - **Ngôn ngữ**: Tên danh mục sản phẩm bằng tiếng Bồ Đào Nha → dùng file `product_category_name_translation.csv` để dịch sang tiếng Anh
> - **Dữ liệu thật, đã ẩn danh**: Tên cửa hàng/đối tác trong review được thay bằng tên các gia tộc Game of Thrones
> - **1 đơn hàng có thể**: có nhiều items, nhiều phương thức thanh toán, nhưng chỉ 1 review
> - **Geolocation** có ~1 triệu dòng (nhiều zip code trùng) → cần deduplicate khi dùng

> [!TIP]
> Có thể kết hợp thêm **Marketing Funnel Dataset** từ cùng Olist: https://www.kaggle.com/olistbr/marketing-funnel-olist để có thêm góc nhìn marketing.

---

## 7. Áp dụng vào dự án Data Lakehouse

Nếu muốn thay thế NYC Taxi trong dự án DE hiện tại, workflow sẽ như sau:

```
CSV Files (9 bảng Olist)
    │
    ▼
PostgreSQL (OLTP) ← Data Generator load CSV → insert records
    │
    ▼
Debezium (CDC) → Kafka (streaming events)
    │
    ▼
Spark + Iceberg (Medallion Architecture)
    ├── Bronze: Raw data từ CSV/Kafka
    ├── Silver: Clean + Join các bảng + computed columns
    └── Gold: daily_sales, category_performance, region_analysis, payment_stats
    │
    ▼
FastAPI (REST API) + Streamlit (Dashboard)
```

### Gold Layer gợi ý:
| Bảng Gold | Mô tả | Tương đương Taxi |
|-----------|--------|-----------------|
| `daily_sales_summary` | Doanh thu/đơn hàng theo ngày | `daily_trip_summary` |
| `hourly_order_patterns` | Xu hướng đặt hàng theo giờ | `hourly_patterns` |
| `category_performance` | Hiệu suất theo danh mục SP | `zone_performance` |
| `region_analysis` | Phân tích theo bang/thành phố | `zone_performance` |
| `payment_analysis` | Phân bố phương thức thanh toán | `payment_analysis` |
| `seller_performance` | Hiệu suất người bán | (mới) |
| `customer_satisfaction` | Phân tích review/rating | (mới) |
| `delivery_performance` | Thời gian giao hàng | (mới) |
