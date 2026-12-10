"""Automated unit and integration tests for the ERP BI pipeline."""

from pathlib import Path
import json

import pandas as pd

from src.data_generator import generate_all_raw_datasets
from src.excel_reporter import generate_excel_report
from src.mdm_cleaner import run_mdm_pipeline


def test_generate_and_clean_pipeline(tmp_path: Path) -> None:
    """Verify raw generation, MDM deduplication/quarantine, and clean outputs."""
    raw_dir = tmp_path / "raw"
    clean_dir = tmp_path / "clean"
    quality_dir = tmp_path / "quality"

    raw_files = generate_all_raw_datasets(seed=123, output_dir=raw_dir)
    assert len(raw_files) == 5
    for file_path in raw_files.values():
        assert file_path.exists()

    summary = run_mdm_pipeline(raw_dir=raw_dir, clean_dir=clean_dir, quality_dir=quality_dir)
    assert summary["total_quarantined"] > 0

    clean_vendors = pd.read_csv(clean_dir / "dim_vendors.csv")
    assert clean_vendors["vat_number"].is_unique

    clean_materials = pd.read_csv(clean_dir / "dim_materials.csv")
    assert (clean_materials["standard_cost_sar"] > 0).all()

    clean_pos = pd.read_csv(clean_dir / "fact_purchase_orders.csv")
    assert (clean_pos["ordered_qty"] > 0).all()
    assert set(clean_pos["material_id"]).issubset(set(clean_materials["material_id"]))

    audit_report = json.loads((quality_dir / "dq_audit_report.json").read_text(encoding="utf-8"))
    assert "tables" in audit_report
    assert "dim_vendors" in audit_report["tables"]


def test_excel_report_generation(tmp_path: Path) -> None:
    """Verify Excel executive workbook is generated with all expected sheets."""
    raw_dir = tmp_path / "raw"
    clean_dir = tmp_path / "clean"
    quality_dir = tmp_path / "quality"
    excel_path = tmp_path / "exports" / "test_report.xlsx"

    generate_all_raw_datasets(seed=99, output_dir=raw_dir)
    run_mdm_pipeline(raw_dir=raw_dir, clean_dir=clean_dir, quality_dir=quality_dir)
    out = generate_excel_report(clean_dir=clean_dir, output_path=excel_path)

    assert out.exists()
    xl = pd.ExcelFile(out)
    assert set(xl.sheet_names) == {
        "Executive_KPIs",
        "Stockout_Reorder_Alerts",
        "Vendor_OTIF_Spend",
        "Operations_SLA_Summary",
    }
