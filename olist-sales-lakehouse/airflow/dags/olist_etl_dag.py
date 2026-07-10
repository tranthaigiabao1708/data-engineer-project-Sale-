"""
==============================================================
OLIST ETL PIPELINE — Airflow DAG
==============================================================
DAG quản lý pipeline ETL theo thứ tự:
  Task 1: Bronze Ingestion   (Extract — CSV → PostgreSQL)
  Task 2: Silver Transform   (Transform — Clean + Enrich)
  Task 3: Gold Aggregation   (Load — Aggregate analytics)
  Task 4: Export Cleaned Data (Export — Silver/Gold → CSV)

Schedule: @daily (mỗi ngày 1 lần, 2:00 AM UTC)
Có thể trigger thủ công từ Airflow UI: http://localhost:8080

Retry: Tự động retry 2 lần nếu task lỗi, chờ 5 phút giữa các lần.
==============================================================
"""

import os
import sys
import logging
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

# ============================================================
# Thêm thư mục ETL vào Python path để import các module
# ============================================================
ETL_DIR = "/app"
if ETL_DIR not in sys.path:
    sys.path.insert(0, ETL_DIR)

logger = logging.getLogger(__name__)


# ============================================================
# DATABASE CONNECTION
# ============================================================
def get_db_engine():
    """Tạo SQLAlchemy engine từ environment variables."""
    from sqlalchemy import create_engine
    
    db_url = (
        f"postgresql://{os.environ['DB_USER']}:{os.environ['DB_PASSWORD']}"
        f"@{os.environ['DB_HOST']}:{os.environ['DB_PORT']}/{os.environ['DB_NAME']}"
    )
    return create_engine(db_url)


# ============================================================
# TASK FUNCTIONS
# ============================================================

def run_bronze(**kwargs):
    """
    Task 1: BRONZE INGESTION (Extract)
    - Quét data/ folders tìm file CSV mới
    - So sánh với file_tracking (đã xử lý chưa?)
    - APPEND file mới vào PostgreSQL bronze schema
    """
    logger.info("🔶 Starting Bronze Ingestion...")
    import bronze_ingestion
    bronze_ingestion.run()
    logger.info("🔶 Bronze Ingestion completed!")


def run_silver(**kwargs):
    """
    Task 2: SILVER TRANSFORMATION (Transform)
    - Đọc TOÀN BỘ dữ liệu từ Bronze
    - Xử lý NULL, outliers, chuẩn hóa
    - Join → Star Schema (fact_orders + dim_*)
    - Full rebuild (TRUNCATE + INSERT)
    """
    logger.info("⬜ Starting Silver Transformation...")
    import silver_transformation
    silver_transformation.run()
    logger.info("⬜ Silver Transformation completed!")


def run_gold(**kwargs):
    """
    Task 3: GOLD AGGREGATION (Load)
    - Đọc từ Silver
    - Tính SUM, AVG, COUNT cho 8 bảng analytics
    - Full rebuild
    """
    logger.info("🟡 Starting Gold Aggregation...")
    import gold_aggregation
    gold_aggregation.run()
    logger.info("🟡 Gold Aggregation completed!")


def run_export(**kwargs):
    """
    Task 4: EXPORT CLEANED DATA
    - Xuất Silver tables → cleaned_data/silver/*.csv
    - Xuất Gold tables → cleaned_data/gold/*.csv
    """
    logger.info("📁 Starting Export Cleaned Data...")
    import export_cleaned_data
    export_cleaned_data.run()
    logger.info("📁 Export Cleaned Data completed!")


# ============================================================
# DAG DEFINITION
# ============================================================

default_args = {
    "owner": "olist-team",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,                              # Retry 2 lần nếu lỗi
    "retry_delay": timedelta(minutes=5),       # Chờ 5 phút giữa các lần retry
}

with DAG(
    dag_id="olist_etl_pipeline",
    default_args=default_args,
    description="Olist E-Commerce ETL Pipeline: Bronze → Silver → Gold → Export",
    schedule_interval="0 2 * * *",             # Chạy mỗi ngày lúc 2:00 AM UTC
    start_date=datetime(2026, 7, 7),
    catchup=False,                             # Không chạy lại các ngày đã qua
    max_active_runs=1,                         # Chỉ cho 1 DAG run tại 1 thời điểm
    tags=["olist", "etl", "lakehouse"],
    doc_md=__doc__,
) as dag:

    # Task 1: Bronze
    bronze_task = PythonOperator(
        task_id="bronze_ingestion",
        python_callable=run_bronze,
        doc_md="""
        ### 🔶 Bronze Ingestion (Extract)
        - Quét `data/` folders tìm file CSV mới
        - So sánh với `file_tracking` table
        - APPEND file mới vào PostgreSQL
        """,
    )

    # Task 2: Silver
    silver_task = PythonOperator(
        task_id="silver_transformation",
        python_callable=run_silver,
        doc_md="""
        ### ⬜ Silver Transformation (Transform)
        - Đọc TOÀN BỘ Bronze data
        - Xử lý NULL, outliers, chuẩn hóa
        - Join → Star Schema
        """,
    )

    # Task 3: Gold
    gold_task = PythonOperator(
        task_id="gold_aggregation",
        python_callable=run_gold,
        doc_md="""
        ### 🟡 Gold Aggregation (Load)
        - Tính aggregations cho Dashboard
        - 8 bảng analytics-ready
        """,
    )

    # Task 4: Export
    export_task = PythonOperator(
        task_id="export_cleaned_data",
        python_callable=run_export,
        doc_md="""
        ### 📁 Export Cleaned Data
        - Xuất Silver/Gold → CSV files
        - Output: `cleaned_data/silver/`, `cleaned_data/gold/`
        """,
    )

    # ============================================================
    # TASK DEPENDENCIES (execution order)
    # ============================================================
    # Bronze → Silver → Gold → Export
    bronze_task >> silver_task >> gold_task >> export_task
