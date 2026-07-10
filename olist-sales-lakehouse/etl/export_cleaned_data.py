"""
==============================================================
EXPORT CLEANED DATA — Xuất dữ liệu đã làm sạch ra CSV
==============================================================
Sau khi Silver transformation xong, script này xuất 4 bảng
Silver (đã clean) và 8 bảng Gold (đã aggregate) ra file CSV
trong thư mục cleaned_data/.

Cấu trúc output:
  cleaned_data/
  ├── silver/                    ← Dữ liệu đã làm sạch
  │   ├── fact_orders.csv        ← Bảng fact (orders + items + payments + reviews)
  │   ├── dim_products.csv       ← Sản phẩm (+ category tiếng Anh)
  │   ├── dim_customers.csv      ← Khách hàng (+ geolocation)
  │   └── dim_sellers.csv        ← Người bán (+ geolocation)
  │
  └── gold/                      ← Dữ liệu đã tổng hợp
      ├── daily_sales_summary.csv
      ├── monthly_revenue.csv
      ├── category_performance.csv
      ├── region_analysis.csv
      ├── payment_analysis.csv
      ├── seller_performance.csv
      ├── delivery_performance.csv
      └── hourly_patterns.csv
==============================================================
"""

import os
import logging
from datetime import datetime
import pandas as pd
from sqlalchemy import create_engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [EXPORT] %(levelname)s — %(message)s"
)
logger = logging.getLogger(__name__)

# Bảng Silver cần export
SILVER_TABLES = [
    "fact_orders",
    "dim_products",
    "dim_customers",
    "dim_sellers",
]

# Bảng Gold cần export
GOLD_TABLES = [
    "daily_sales_summary",
    "monthly_revenue",
    "category_performance",
    "region_analysis",
    "payment_analysis",
    "seller_performance",
    "delivery_performance",
    "hourly_patterns",
]


def get_engine():
    db_url = (
        f"postgresql://{os.environ['DB_USER']}:{os.environ['DB_PASSWORD']}"
        f"@{os.environ['DB_HOST']}:{os.environ['DB_PORT']}/{os.environ['DB_NAME']}"
    )
    return create_engine(db_url)


def export_tables(engine, schema, tables, output_dir):
    """
    Xuất danh sách bảng từ PostgreSQL ra file CSV.
    
    Args:
        engine: SQLAlchemy engine
        schema: Tên schema (silver hoặc gold)
        tables: Danh sách tên bảng
        output_dir: Thư mục output gốc (cleaned_data/)
    """
    schema_dir = os.path.join(output_dir, schema)
    os.makedirs(schema_dir, exist_ok=True)
    
    total_records = 0
    
    for table_name in tables:
        try:
            # Đọc từ PostgreSQL
            df = pd.read_sql(f"SELECT * FROM {schema}.{table_name}", engine)
            
            # Xuất ra CSV
            csv_path = os.path.join(schema_dir, f"{table_name}.csv")
            df.to_csv(csv_path, index=False, encoding="utf-8-sig")
            
            total_records += len(df)
            file_size = os.path.getsize(csv_path)
            logger.info(
                f"   ✅ {schema}.{table_name} → {table_name}.csv "
                f"({len(df):,} records, {file_size/1024:.0f} KB)"
            )
            
        except Exception as e:
            logger.error(f"   ❌ Lỗi export {schema}.{table_name}: {e}")
    
    return total_records


def run(engine=None):
    """Entry point cho export cleaned data."""
    logger.info("=" * 60)
    logger.info("📁 EXPORT CLEANED DATA — Xuất dữ liệu đã làm sạch")
    logger.info("=" * 60)
    
    if engine is None:
        engine = get_engine()
    
    # Output directory
    output_dir = os.environ.get("CLEANED_DATA_DIR", "/cleaned_data")
    
    logger.info(f"📂 Output directory: {output_dir}")
    logger.info("")
    
    # Export Silver tables
    logger.info("⬜ Exporting SILVER tables (dữ liệu đã làm sạch)...")
    silver_records = export_tables(engine, "silver", SILVER_TABLES, output_dir)
    logger.info(f"   📊 Silver total: {silver_records:,} records")
    logger.info("")
    
    # Export Gold tables
    logger.info("🟡 Exporting GOLD tables (dữ liệu đã tổng hợp)...")
    gold_records = export_tables(engine, "gold", GOLD_TABLES, output_dir)
    logger.info(f"   📊 Gold total: {gold_records:,} records")
    logger.info("")
    
    logger.info(f"📁 EXPORT HOÀN TẤT — {silver_records + gold_records:,} records → {output_dir}/")
    
    return silver_records + gold_records


if __name__ == "__main__":
    run()
