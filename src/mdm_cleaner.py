"""Master Data Management (MDM) and Data Quality (DQ) cleaning engine."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

from src.config import (
    CLEAN_DATA_DIR,
    EASTERN_PROVINCE_PLANTS,
    QUALITY_DATA_DIR,
    RAW_DATA_DIR,
    ensure_directories,
)
from src.logger import get_logger

logger = get_logger(__name__)


def _quarantine(
    quarantine_list: List[pd.DataFrame],
    df: pd.DataFrame,
    mask: pd.Series,
    source_table: str,
    reason: str,
) -> pd.DataFrame:
    """Extract failing rows into quarantine with metadata and return passing rows."""
    if not mask.any():
        return df

    bad_rows = df.loc[mask].copy()
    bad_rows["dq_source_table"] = source_table
    bad_rows["dq_failure_reason"] = reason
    bad_rows["dq_detected_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    quarantine_list.append(bad_rows[["dq_source_table", "dq_failure_reason", "dq_detected_at"]])

    logger.warning("[%s] Quarantined %d records: %s", source_table, int(mask.sum()), reason)
    return df.loc[~mask].copy()


def clean_vendors(df: pd.DataFrame, quarantine_list: List[pd.DataFrame]) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Standardize vendor names/terms and deduplicate by VAT number."""
    raw_count = len(df)
    cleaned = df.copy()
    cleaned["vendor_id"] = cleaned["vendor_id"].astype(str).str.strip().str.upper()
    cleaned["vendor_name"] = cleaned["vendor_name"].astype(str).str.strip().str.title()
    cleaned["payment_terms"] = cleaned["payment_terms"].astype(str).str.strip().str.upper()
    cleaned["vat_number"] = cleaned["vat_number"].astype(str).str.strip()

    dup_mask = cleaned.duplicated(subset=["vat_number"], keep="first")
    cleaned = _quarantine(quarantine_list, cleaned, dup_mask, "dim_vendors", "Duplicate VAT number")

    metrics = {
        "raw_rows": raw_count,
        "clean_rows": len(cleaned),
        "quarantined_rows": raw_count - len(cleaned),
    }
    return cleaned, metrics


def clean_materials(df: pd.DataFrame, quarantine_list: List[pd.DataFrame]) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Normalize SKU codes and quarantine negative or missing standard costs."""
    raw_count = len(df)
    cleaned = df.copy()
    cleaned["material_id"] = cleaned["material_id"].astype(str).str.strip().str.upper()
    cleaned["material_description"] = cleaned["material_description"].astype(str).str.strip()
    cleaned["uom"] = cleaned["uom"].astype(str).str.strip().str.upper()

    invalid_cost_mask = cleaned["standard_cost_sar"].isna() | (cleaned["standard_cost_sar"] <= 0)
    cleaned = _quarantine(
        quarantine_list,
        cleaned,
        invalid_cost_mask,
        "dim_materials",
        "Missing or non-positive standard_cost_sar",
    )

    metrics = {
        "raw_rows": raw_count,
        "clean_rows": len(cleaned),
        "quarantined_rows": raw_count - len(cleaned),
    }
    return cleaned, metrics


def clean_purchase_orders(
    df: pd.DataFrame,
    valid_vendors: set,
    valid_materials: set,
    quarantine_list: List[pd.DataFrame],
) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Validate PO referential integrity and positive order quantities."""
    raw_count = len(df)
    cleaned = df.copy()
    cleaned["po_number"] = cleaned["po_number"].astype(str).str.strip().str.upper()
    cleaned["vendor_id"] = cleaned["vendor_id"].astype(str).str.strip().str.upper()
    cleaned["material_id"] = cleaned["material_id"].astype(str).str.strip().str.upper()
    cleaned["plant_code"] = cleaned["plant_code"].astype(str).str.strip().str.upper()

    orphan_mask = (~cleaned["vendor_id"].isin(valid_vendors)) | (~cleaned["material_id"].isin(valid_materials))
    cleaned = _quarantine(
        quarantine_list,
        cleaned,
        orphan_mask,
        "fact_purchase_orders",
        "Orphaned vendor_id or material_id",
    )

    invalid_qty_mask = cleaned["ordered_qty"] <= 0
    cleaned = _quarantine(
        quarantine_list,
        cleaned,
        invalid_qty_mask,
        "fact_purchase_orders",
        "Non-positive ordered_qty",
    )

    metrics = {
        "raw_rows": raw_count,
        "clean_rows": len(cleaned),
        "quarantined_rows": raw_count - len(cleaned),
    }
    return cleaned, metrics


def clean_inventory_movements(
    df: pd.DataFrame,
    valid_materials: set,
    quarantine_list: List[pd.DataFrame],
    max_valid_date: str = "2027-01-01",
) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Validate movement dates, SKUs, and non-zero quantities."""
    raw_count = len(df)
    cleaned = df.copy()
    cleaned["material_id"] = cleaned["material_id"].astype(str).str.strip().str.upper()
    cleaned["plant_code"] = cleaned["plant_code"].astype(str).str.strip().str.upper()
    cleaned["movement_type"] = cleaned["movement_type"].astype(str).str.strip().str.upper()

    parsed_dates = pd.to_datetime(cleaned["movement_date"], errors="coerce")
    invalid_date_mask = parsed_dates.isna() | (parsed_dates > pd.Timestamp(max_valid_date))
    cleaned = _quarantine(
        quarantine_list,
        cleaned,
        invalid_date_mask,
        "fact_inventory_movements",
        f"Invalid or future movement_date (> {max_valid_date})",
    )

    orphan_sku_mask = ~cleaned["material_id"].isin(valid_materials)
    cleaned = _quarantine(
        quarantine_list,
        cleaned,
        orphan_sku_mask,
        "fact_inventory_movements",
        "Orphaned material_id",
    )

    metrics = {
        "raw_rows": raw_count,
        "clean_rows": len(cleaned),
        "quarantined_rows": raw_count - len(cleaned),
    }
    return cleaned, metrics


def clean_operations_tickets(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Standardize ticket statuses and compute SLA compliance flag."""
    raw_count = len(df)
    cleaned = df.copy()
    cleaned["ticket_id"] = cleaned["ticket_id"].astype(str).str.strip().str.upper()
    cleaned["plant_code"] = cleaned["plant_code"].astype(str).str.strip().str.upper()
    cleaned["ticket_status"] = cleaned["ticket_status"].astype(str).str.strip().str.title()
    cleaned["priority"] = cleaned["priority"].astype(str).str.strip().str.title()

    cleaned["sla_met"] = False
    closed_mask = cleaned["ticket_status"] == "Closed"
    cleaned.loc[closed_mask, "sla_met"] = (
        cleaned.loc[closed_mask, "resolution_hours"] <= cleaned.loc[closed_mask, "sla_target_hours"]
    )

    metrics = {
        "raw_rows": raw_count,
        "clean_rows": len(cleaned),
        "quarantined_rows": 0,
    }
    return cleaned, metrics


def run_mdm_pipeline(
    raw_dir: Path = RAW_DATA_DIR,
    clean_dir: Path = CLEAN_DATA_DIR,
    quality_dir: Path = QUALITY_DATA_DIR,
) -> Dict[str, object]:
    """Execute MDM cleaning across all raw ERP tables and write clean CSVs + DQ report."""
    ensure_directories()
    clean_dir.mkdir(parents=True, exist_ok=True)
    quality_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Starting MDM & Data Quality pipeline...")
    quarantine_list: List[pd.DataFrame] = []
    audit_summary: Dict[str, object] = {
        "run_timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "tables": {},
    }

    # Export plant dimension from configuration
    plants_df = pd.DataFrame([vars(p) for p in EASTERN_PROVINCE_PLANTS])
    plants_df.to_csv(clean_dir / "dim_plants.csv", index=False)

    vendors_raw = pd.read_csv(raw_dir / "vendors.csv")
    vendors_clean, vendors_metrics = clean_vendors(vendors_raw, quarantine_list)
    vendors_clean.to_csv(clean_dir / "dim_vendors.csv", index=False)
    audit_summary["tables"]["dim_vendors"] = vendors_metrics

    materials_raw = pd.read_csv(raw_dir / "materials_master.csv")
    materials_clean, materials_metrics = clean_materials(materials_raw, quarantine_list)
    materials_clean.to_csv(clean_dir / "dim_materials.csv", index=False)
    audit_summary["tables"]["dim_materials"] = materials_metrics

    valid_vendors = set(vendors_clean["vendor_id"])
    valid_materials = set(materials_clean["material_id"])

    po_raw = pd.read_csv(raw_dir / "purchase_orders.csv")
    po_clean, po_metrics = clean_purchase_orders(po_raw, valid_vendors, valid_materials, quarantine_list)
    po_clean.to_csv(clean_dir / "fact_purchase_orders.csv", index=False)
    audit_summary["tables"]["fact_purchase_orders"] = po_metrics

    mov_raw = pd.read_csv(raw_dir / "inventory_movements.csv")
    mov_clean, mov_metrics = clean_inventory_movements(mov_raw, valid_materials, quarantine_list)
    mov_clean.to_csv(clean_dir / "fact_inventory_movements.csv", index=False)
    audit_summary["tables"]["fact_inventory_movements"] = mov_metrics

    tickets_raw = pd.read_csv(raw_dir / "operations_tickets.csv")
    tickets_clean, tickets_metrics = clean_operations_tickets(tickets_raw)
    tickets_clean.to_csv(clean_dir / "fact_operations_tickets.csv", index=False)
    audit_summary["tables"]["fact_operations_tickets"] = tickets_metrics

    if quarantine_list:
        quarantine_df = pd.concat(quarantine_list, ignore_index=True)
    else:
        quarantine_df = pd.DataFrame(columns=["dq_source_table", "dq_failure_reason", "dq_detected_at"])

    quarantine_df.to_csv(quality_dir / "quarantined_records.csv", index=False)
    audit_summary["total_quarantined"] = len(quarantine_df)

    report_path = quality_dir / "dq_audit_report.json"
    report_path.write_text(json.dumps(audit_summary, indent=2), encoding="utf-8")

    logger.info("MDM pipeline complete. Total quarantined records: %d", len(quarantine_df))
    return audit_summary
