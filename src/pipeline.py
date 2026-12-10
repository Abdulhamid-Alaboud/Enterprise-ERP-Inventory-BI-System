"""CLI orchestrator for the Enterprise ERP Inventory & Operations BI pipeline."""

import argparse
import sys
from typing import List

from src.data_generator import generate_all_raw_datasets
from src.db_loader import load_clean_data_to_sql
from src.excel_reporter import generate_excel_report
from src.logger import get_logger
from src.mdm_cleaner import run_mdm_pipeline

logger = get_logger(__name__)


def parse_args(argv: List[str] | None = None) -> argparse.Namespace:
    """Parse pipeline CLI flags."""
    parser = argparse.ArgumentParser(
        description="Enterprise ERP Inventory & Operations BI System Pipeline",
    )
    parser.add_argument("--all", action="store_true", help="Run full end-to-end pipeline.")
    parser.add_argument("--generate", action="store_true", help="Generate raw ERP CSV datasets.")
    parser.add_argument("--clean", action="store_true", help="Run MDM cleaning and DQ audit.")
    parser.add_argument("--load-db", action="store_true", help="Load clean data into SQL Server 2022.")
    parser.add_argument("--export-excel", action="store_true", help="Export formatted Excel report.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for synthetic data generation.")
    return parser.parse_args(argv)


def main(argv: List[str] | None = None) -> int:
    """Execute requested pipeline stages."""
    args = parse_args(argv)
    run_all = args.all or not (args.generate or args.clean or args.load_db or args.export_excel)

    try:
        if run_all or args.generate:
            generate_all_raw_datasets(seed=args.seed)

        if run_all or args.clean:
            run_mdm_pipeline()

        if run_all or args.load_db:
            load_clean_data_to_sql()

        if run_all or args.export_excel:
            generate_excel_report()

        logger.info("Pipeline execution finished successfully.")
        return 0
    except Exception as exc:
        logger.exception("Pipeline failed with error: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
