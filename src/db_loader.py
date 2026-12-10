"""SQL Server 2022 schema initializer and bulk data loader."""

from pathlib import Path
import re
from typing import List, Tuple
from urllib.parse import quote_plus

import pandas as pd
import pyodbc
from sqlalchemy import create_engine

from src.config import CLEAN_DATA_DIR, DatabaseConfig, SQL_DIR
from src.logger import get_logger

logger = get_logger(__name__)

LOAD_ORDER: List[Tuple[str, str]] = [
    ("dim_plants.csv", "dim_plants"),
    ("dim_vendors.csv", "dim_vendors"),
    ("dim_materials.csv", "dim_materials"),
    ("fact_purchase_orders.csv", "fact_purchase_orders"),
    ("fact_inventory_movements.csv", "fact_inventory_movements"),
    ("fact_operations_tickets.csv", "fact_operations_tickets"),
]


def _split_tsql_batches(sql_text: str) -> List[str]:
    """Split a T-SQL script on standalone GO batch separators."""
    batches = re.split(r"^\s*GO\s*;?\s*$", sql_text, flags=re.MULTILINE | re.IGNORECASE)
    return [batch.strip() for batch in batches if batch.strip()]


def execute_sql_script(script_path: Path, db_config: DatabaseConfig, database_override: str | None = None) -> None:
    """Execute a T-SQL script file batch-by-batch using pyodbc with autocommit."""
    sql_text = script_path.read_text(encoding="utf-8")
    batches = _split_tsql_batches(sql_text)
    conn_str = db_config.odbc_connection_string(database_override=database_override)

    logger.info("Executing SQL script %s (%d batches)...", script_path.name, len(batches))
    with pyodbc.connect(conn_str, autocommit=True) as conn:
        cursor = conn.cursor()
        for idx, batch in enumerate(batches, start=1):
            try:
                cursor.execute(batch)
            except pyodbc.Error as exc:
                logger.error("Failed on %s batch %d: %s", script_path.name, idx, exc)
                raise


def load_clean_data_to_sql(
    clean_dir: Path = CLEAN_DATA_DIR,
    sql_dir: Path = SQL_DIR,
    db_config: DatabaseConfig | None = None,
) -> None:
    """Initialize schema, load clean CSVs into SQL Server, and deploy analytical views."""
    config = db_config or DatabaseConfig()

    # Connect to master first so 01_schema.sql can create EnterpriseERP_BI if missing
    execute_sql_script(sql_dir / "01_schema.sql", config, database_override="master")

    odbc_encoded = quote_plus(config.odbc_connection_string())
    engine = create_engine(f"mssql+pyodbc:///?odbc_connect={odbc_encoded}", fast_executemany=True)

    for csv_name, table_name in LOAD_ORDER:
        csv_path = clean_dir / csv_name
        if not csv_path.exists():
            raise FileNotFoundError(f"Clean dataset not found: {csv_path}")

        df = pd.read_csv(csv_path)
        logger.info("Loading %d rows into dbo.%s...", len(df), table_name)
        df.to_sql(
            name=table_name,
            con=engine,
            schema="dbo",
            if_exists="append",
            index=False,
            chunksize=1000,
        )

    engine.dispose()
    execute_sql_script(sql_dir / "02_views_kpis.sql", config)
    logger.info("SQL Server load & analytical views deployment completed successfully.")
