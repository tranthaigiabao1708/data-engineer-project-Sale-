"""
==============================================================
ETL PIPELINE ORCHESTRATOR
==============================================================
Chạy toàn bộ ETL pipeline theo thứ tự:
  1. BRONZE — Extract: CSV → PostgreSQL (raw)
  2. SILVER — Transform: Clean + Validate + Enrich
  3. GOLD — Load: Aggregate → Analytics-ready tables
  4. EXPORT — Xuất dữ liệu đã làm sạch ra CSV (cleaned_data/)

Usage:
  python pipeline.py          # Chạy toàn bộ pipeline
  python pipeline.py bronze   # Chỉ chạy Bronze
  python pipeline.py silver   # Chỉ chạy Silver  
  python pipeline.py gold     # Chỉ chạy Gold
  python pipeline.py export   # Chỉ xuất cleaned data
==============================================================
"""

import sys
import time
import logging
from datetime import datetime

import bronze_ingestion
import silver_transformation
import gold_aggregation
import export_cleaned_data

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [PIPELINE] %(levelname)s — %(message)s"
)
logger = logging.getLogger(__name__)


def run_pipeline(layers=None):
    """
    Chạy ETL pipeline.
    
    Args:
        layers: List of layers to run. None = all layers.
                Options: ['bronze', 'silver', 'gold', 'export']
    """
    if layers is None:
        layers = ["bronze", "silver", "gold", "export"]
    
    pipeline_start = datetime.now()
    
    logger.info("╔" + "═" * 58 + "╗")
    logger.info("║   🚀 OLIST SALES ETL PIPELINE                            ║")
    logger.info("║   Brazilian E-Commerce Data Lakehouse                     ║")
    logger.info("╚" + "═" * 58 + "╝")
    logger.info(f"Layers to run: {layers}")
    logger.info("")
    
    results = {}
    
    # ============================================================
    # STEP 1: BRONZE (Extract)
    # ============================================================
    if "bronze" in layers:
        logger.info("━" * 60)
        logger.info("STEP 1/3: BRONZE INGESTION (Extract)")
        logger.info("━" * 60)
        start = time.time()
        try:
            bronze_ingestion.run()
            results["bronze"] = {"status": "✅ SUCCESS", "time": f"{time.time()-start:.1f}s"}
        except Exception as e:
            results["bronze"] = {"status": "❌ FAILED", "error": str(e)}
            logger.error(f"Bronze failed: {e}")
            raise
        logger.info("")
    
    # ============================================================
    # STEP 2: SILVER (Transform)
    # ============================================================
    if "silver" in layers:
        logger.info("━" * 60)
        logger.info("STEP 2/3: SILVER TRANSFORMATION (Transform)")
        logger.info("━" * 60)
        start = time.time()
        try:
            silver_transformation.run()
            results["silver"] = {"status": "✅ SUCCESS", "time": f"{time.time()-start:.1f}s"}
        except Exception as e:
            results["silver"] = {"status": "❌ FAILED", "error": str(e)}
            logger.error(f"Silver failed: {e}")
            raise
        logger.info("")
    
    # ============================================================
    # STEP 3: GOLD (Load / Aggregate)
    # ============================================================
    if "gold" in layers:
        logger.info("━" * 60)
        logger.info("STEP 3/3: GOLD AGGREGATION (Load)")
        logger.info("━" * 60)
        start = time.time()
        try:
            gold_aggregation.run()
            results["gold"] = {"status": "✅ SUCCESS", "time": f"{time.time()-start:.1f}s"}
        except Exception as e:
            results["gold"] = {"status": "❌ FAILED", "error": str(e)}
            logger.error(f"Gold failed: {e}")
            raise
    
    # ============================================================
    # STEP 4: EXPORT (Xuất cleaned data ra CSV)
    # ============================================================
    if "export" in layers:
        logger.info("━" * 60)
        logger.info("STEP 4/4: EXPORT CLEANED DATA")
        logger.info("━" * 60)
        start = time.time()
        try:
            export_cleaned_data.run()
            results["export"] = {"status": "✅ SUCCESS", "time": f"{time.time()-start:.1f}s"}
        except Exception as e:
            results["export"] = {"status": "❌ FAILED", "error": str(e)}
            logger.error(f"Export failed: {e}")
            raise
    
    # ============================================================
    # SUMMARY
    # ============================================================
    total_time = (datetime.now() - pipeline_start).total_seconds()
    
    logger.info("")
    logger.info("╔" + "═" * 58 + "╗")
    logger.info("║   📋 PIPELINE SUMMARY                                    ║")
    logger.info("╠" + "═" * 58 + "╣")
    for layer, result in results.items():
        status = result["status"]
        elapsed = result.get("time", "N/A")
        logger.info(f"║   {layer.upper():8s} │ {status:15s} │ {elapsed:>8s}           ║")
    logger.info("╠" + "═" * 58 + "╣")
    logger.info(f"║   Total time: {total_time:.1f}s                                    ║")
    logger.info("╚" + "═" * 58 + "╝")


if __name__ == "__main__":
    # Parse command line arguments
    if len(sys.argv) > 1:
        layers = [arg.lower() for arg in sys.argv[1:] if arg.lower() in ("bronze", "silver", "gold", "export")]
        if not layers:
            print("Usage: python pipeline.py [bronze] [silver] [gold] [export]")
            sys.exit(1)
        run_pipeline(layers)
    else:
        run_pipeline()
