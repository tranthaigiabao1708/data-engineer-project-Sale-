"""
==============================================================
BRONZE INGESTION — Extract: CSV Files → PostgreSQL Bronze Schema
==============================================================
INCREMENTAL LOADING — Quét từng subfolder trong /data/:

  data/
  ├── orders/           ← Đưa file CSV đơn hàng vào đây
  ├── order_items/      ← Đưa file CSV chi tiết sản phẩm vào đây
  ├── order_payments/   ← Đưa file CSV thanh toán vào đây
  ├── order_reviews/    ← Đưa file CSV đánh giá vào đây
  ├── customers/        ← Đưa file CSV khách hàng vào đây
  ├── products/         ← Đưa file CSV sản phẩm vào đây
  ├── sellers/          ← Đưa file CSV người bán vào đây
  ├── geolocation/      ← Đưa file CSV vị trí vào đây
  └── category_translation/ ← Đưa file CSV danh mục vào đây

Cơ chế hoạt động:
  1. Quét tất cả file .csv trong mỗi subfolder
  2. Kiểm tra bảng public.file_tracking xem file đã xử lý chưa
  3. Chỉ load những file MỚI (chưa có trong file_tracking)
  4. APPEND data vào Bronze table (không truncate)
  5. Ghi lại file đã xử lý vào file_tracking

→ Khi có file mới: chỉ cần copy vào đúng folder, chạy lại pipeline
  → Pipeline tự nhận diện và chỉ load file mới
==============================================================
"""

import os
import glob
import logging
from datetime import datetime
import pandas as pd
from sqlalchemy import create_engine, text

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [BRONZE] %(levelname)s — %(message)s"
)
logger = logging.getLogger(__name__)

# ============================================================
# Mapping: subfolder name → Bronze table name
# Mỗi subfolder chứa các file CSV cùng loại
# ============================================================
FOLDER_TABLE_MAP = {
    "orders":               "orders",
    "order_items":          "order_items",
    "order_payments":       "order_payments",
    "order_reviews":        "order_reviews",
    "customers":            "customers",
    "products":             "products",
    "sellers":              "sellers",
    "geolocation":          "geolocation",
    "category_translation": "category_translation",
}


def get_engine():
    """Tạo SQLAlchemy engine kết nối PostgreSQL."""
    db_url = (
        f"postgresql://{os.environ['DB_USER']}:{os.environ['DB_PASSWORD']}"
        f"@{os.environ['DB_HOST']}:{os.environ['DB_PORT']}/{os.environ['DB_NAME']}"
    )
    return create_engine(db_url)


def log_etl(engine, table_name, records_count, status, message, started_at):
    """Ghi log ETL vào bảng public.etl_log."""
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO public.etl_log (layer, table_name, records_count, status, message, started_at)
                VALUES (:layer, :table_name, :records_count, :status, :message, :started_at)
            """),
            {
                "layer": "bronze",
                "table_name": table_name,
                "records_count": records_count,
                "status": status,
                "message": message,
                "started_at": started_at,
            }
        )


def get_processed_files(engine, folder_name):
    """
    Lấy danh sách file đã xử lý từ bảng file_tracking.
    Returns: set of file names đã processed thành công.
    """
    with engine.connect() as conn:
        result = conn.execute(
            text("""
                SELECT file_name FROM public.file_tracking
                WHERE folder_name = :folder AND status = 'SUCCESS'
            """),
            {"folder": folder_name}
        )
        return {row[0] for row in result.fetchall()}


def mark_file_processed(engine, folder_name, file_name, file_size, records, status="SUCCESS"):
    """Ghi nhận file đã xử lý vào file_tracking."""
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO public.file_tracking (folder_name, file_name, file_size_bytes, records_loaded, status)
                VALUES (:folder, :file, :size, :records, :status)
                ON CONFLICT (folder_name, file_name)
                DO UPDATE SET
                    file_size_bytes = EXCLUDED.file_size_bytes,
                    records_loaded = EXCLUDED.records_loaded,
                    status = EXCLUDED.status,
                    processed_at = NOW()
            """),
            {
                "folder": folder_name,
                "file": file_name,
                "size": file_size,
                "records": records,
                "status": status,
            }
        )


def discover_new_files(data_dir, folder_name, processed_files):
    """
    Tìm các file CSV mới trong folder chưa được xử lý.
    
    Args:
        data_dir: Đường dẫn gốc /data/
        folder_name: Tên subfolder (ví dụ: 'orders')
        processed_files: Set các file đã xử lý
    
    Returns:
        List các đường dẫn file mới cần xử lý
    """
    folder_path = os.path.join(data_dir, folder_name)
    
    if not os.path.exists(folder_path):
        logger.warning(f"⚠️  Folder không tồn tại: {folder_path}")
        return []
    
    # Tìm tất cả file .csv trong folder
    all_csv = glob.glob(os.path.join(folder_path, "*.csv"))
    
    # Lọc ra file chưa xử lý
    new_files = []
    for filepath in sorted(all_csv):
        filename = os.path.basename(filepath)
        if filename not in processed_files:
            new_files.append(filepath)
    
    return new_files


def load_csv_to_bronze(engine, data_dir: str):
    """
    Incremental loading: Quét từng subfolder, chỉ load file mới.
    
    Quy trình cho mỗi folder:
    1. Lấy danh sách file đã xử lý từ file_tracking
    2. Tìm file mới trong folder
    3. Đọc từng file mới bằng pandas
    4. Thêm metadata (_source_file, _loaded_at)
    5. APPEND vào Bronze table (không truncate!)
    6. Ghi nhận file vào file_tracking
    """
    total_new_records = 0
    total_new_files = 0
    total_skipped_files = 0
    
    for folder_name, table_name in FOLDER_TABLE_MAP.items():
        started_at = datetime.now()
        
        # 1. Lấy danh sách file đã xử lý
        processed_files = get_processed_files(engine, folder_name)
        
        # 2. Tìm file mới
        new_files = discover_new_files(data_dir, folder_name, processed_files)
        
        # Count skipped
        folder_path = os.path.join(data_dir, folder_name)
        if os.path.exists(folder_path):
            all_csv_count = len(glob.glob(os.path.join(folder_path, "*.csv")))
            skipped = all_csv_count - len(new_files)
            total_skipped_files += skipped
            if skipped > 0:
                logger.info(f"⏭️  {folder_name}/: {skipped} file(s) đã xử lý trước đó → skip")
        
        if not new_files:
            logger.info(f"✓  {folder_name}/: Không có file mới")
            continue
        
        logger.info(f"📂 {folder_name}/: Phát hiện {len(new_files)} file mới")
        
        # 3. Load từng file mới
        folder_records = 0
        for filepath in new_files:
            filename = os.path.basename(filepath)
            file_size = os.path.getsize(filepath)
            
            try:
                # Đọc CSV
                logger.info(f"   📖 Đọc: {filename} ({file_size/1024:.0f} KB)")
                df = pd.read_csv(filepath)
                
                # Thêm metadata
                df["_source_file"] = filename
                df["_loaded_at"] = datetime.now()
                
                # APPEND vào Bronze (KHÔNG truncate!)
                df.to_sql(
                    table_name,
                    engine,
                    schema="bronze",
                    if_exists="append",
                    index=False,
                    method="multi",
                    chunksize=5000,
                )
                
                # Ghi nhận file đã xử lý
                mark_file_processed(engine, folder_name, filename, file_size, len(df))
                
                folder_records += len(df)
                total_new_files += 1
                logger.info(f"   ✅ Loaded {len(df):,} records từ {filename}")
                
            except Exception as e:
                logger.error(f"   ❌ Lỗi khi load {filename}: {e}")
                mark_file_processed(engine, folder_name, filename, file_size, 0, "FAILED")
                raise
        
        total_new_records += folder_records
        log_etl(engine, table_name, folder_records, "SUCCESS",
                f"Incremental: {len(new_files)} new file(s)", started_at)
    
    logger.info("")
    logger.info(f"📊 Kết quả Bronze Ingestion:")
    logger.info(f"   🆕 File mới:   {total_new_files}")
    logger.info(f"   ⏭️  File skip:  {total_skipped_files}")
    logger.info(f"   📥 Records:    {total_new_records:,}")
    
    return total_new_records


def get_file_tracking_summary(engine):
    """Hiển thị tổng kết file tracking."""
    with engine.connect() as conn:
        result = conn.execute(text("""
            SELECT folder_name, COUNT(*) as files, SUM(records_loaded) as records
            FROM public.file_tracking
            WHERE status = 'SUCCESS'
            GROUP BY folder_name
            ORDER BY folder_name
        """))
        rows = result.fetchall()
    
    if rows:
        logger.info("📋 File Tracking Summary:")
        logger.info(f"   {'Folder':<25s} {'Files':>6s} {'Records':>10s}")
        logger.info(f"   {'─'*25} {'─'*6} {'─'*10}")
        for row in rows:
            logger.info(f"   {row[0]:<25s} {row[1]:>6d} {row[2]:>10,d}")


def run(engine=None):
    """Entry point cho Bronze ingestion."""
    logger.info("=" * 60)
    logger.info("🔶 BẮT ĐẦU BRONZE INGESTION (Extract — Incremental)")
    logger.info("=" * 60)
    logger.info("")
    logger.info("📁 Cấu trúc data/:")
    logger.info("   data/")
    for folder in FOLDER_TABLE_MAP:
        logger.info(f"   ├── {folder}/")
    logger.info("")
    
    if engine is None:
        engine = get_engine()
    
    data_dir = os.environ.get("DATA_DIR", "/data")
    total = load_csv_to_bronze(engine, data_dir)
    
    logger.info("")
    get_file_tracking_summary(engine)
    logger.info("")
    logger.info(f"🔶 BRONZE HOÀN TẤT — {total:,} new records loaded")
    
    return total


if __name__ == "__main__":
    run()
