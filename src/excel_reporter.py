"""Formatted multi-sheet Executive Excel Report generator."""

from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import pandas as pd

from src.config import CLEAN_DATA_DIR, EXPORTS_DIR, ensure_directories
from src.logger import get_logger

logger = get_logger(__name__)

HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")


def _style_worksheet(ws: openpyxl.worksheet.worksheet.Worksheet) -> None:
    """Apply header styling, auto-filter, freeze panes, and auto-fit column widths."""
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for col_idx, column_cells in enumerate(ws.columns, start=1):
        max_len = max(len(str(cell.value or "")) for cell in column_cells)
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 4, 12), 42)


def generate_excel_report(
    clean_dir: Path = CLEAN_DATA_DIR,
    output_path: Path = EXPORTS_DIR / "ERP_Inventory_Operations_Report.xlsx",
) -> Path:
    """Build a multi-sheet executive Excel workbook from clean ERP datasets."""
    ensure_directories()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    plants = pd.read_csv(clean_dir / "dim_plants.csv")
    vendors = pd.read_csv(clean_dir / "dim_vendors.csv")
    materials = pd.read_csv(clean_dir / "dim_materials.csv")
    pos = pd.read_csv(clean_dir / "fact_purchase_orders.csv")
    movements = pd.read_csv(clean_dir / "fact_inventory_movements.csv")
    tickets = pd.read_csv(clean_dir / "fact_operations_tickets.csv")

    # 1. Stock-on-Hand & Reorder Risk
    soh = (
        movements.groupby(["plant_code", "material_id"], as_index=False)["quantity"]
        .sum()
        .rename(columns={"quantity": "stock_on_hand"})
    )
    soh = soh.merge(plants[["plant_code", "plant_name", "city"]], on="plant_code", how="left")
    soh = soh.merge(
        materials[["material_id", "material_description", "category", "standard_cost_sar", "safety_stock", "reorder_point"]],
        on="material_id",
        how="left",
    )
    soh["inventory_value_sar"] = (soh["stock_on_hand"] * soh["standard_cost_sar"]).round(2)
    soh["stock_status"] = soh.apply(
        lambda r: "Stockout"
        if r["stock_on_hand"] <= 0
        else ("Critical" if r["stock_on_hand"] <= r["safety_stock"] else ("Reorder" if r["stock_on_hand"] <= r["reorder_point"] else "Healthy")),
        axis=1,
    )
    stockout_alerts = soh[soh["stock_status"] != "Healthy"].sort_values("stock_on_hand")

    # 2. Vendor Spend & OTIF Summary
    pos["po_value_sar"] = pos["ordered_qty"] * pos["unit_price_sar"]
    pos["on_time_in_full"] = (
        (pos["po_status"] == "Received")
        & (pos["actual_delivery_date"] <= pos["expected_delivery_date"])
        & (pos["received_qty"] >= pos["ordered_qty"])
    )
    vendor_perf = (
        pos.groupby("vendor_id", as_index=False)
        .agg(
            total_pos=("po_number", "count"),
            total_spend_sar=("po_value_sar", "sum"),
            otif_rate_pct=("on_time_in_full", lambda s: round(100.0 * s.mean(), 2)),
        )
        .merge(vendors[["vendor_id", "vendor_name", "city", "payment_terms"]], on="vendor_id", how="left")
        .sort_values("total_spend_sar", ascending=False)
    )
    vendor_perf["total_spend_sar"] = vendor_perf["total_spend_sar"].round(2)

    # 3. Operations SLA Summary
    closed_tickets = tickets[tickets["ticket_status"] == "Closed"].copy()
    sla_summary = (
        closed_tickets.groupby(["plant_code", "priority"], as_index=False)
        .agg(
            closed_tickets=("ticket_id", "count"),
            sla_met_count=("sla_met", "sum"),
            avg_resolution_hours=("resolution_hours", "mean"),
        )
        .merge(plants[["plant_code", "plant_name"]], on="plant_code", how="left")
    )
    sla_summary["sla_compliance_pct"] = (100.0 * sla_summary["sla_met_count"] / sla_summary["closed_tickets"]).round(2)
    sla_summary["avg_resolution_hours"] = sla_summary["avg_resolution_hours"].round(2)

    # 4. Executive KPI Summary Sheet
    exec_kpis = pd.DataFrame(
        [
            {"KPI": "Total Inventory Valuation (SAR)", "Value": round(float(soh["inventory_value_sar"].sum()), 2)},
            {"KPI": "Total Active Vendors", "Value": int(len(vendors))},
            {"KPI": "Total Active SKUs", "Value": int(len(materials))},
            {"KPI": "Total Procurement Spend (SAR)", "Value": round(float(pos["po_value_sar"].sum()), 2)},
            {"KPI": "SKU-Plant Locations Needing Reorder/Alert", "Value": int(len(stockout_alerts))},
            {"KPI": "Overall Operations SLA Compliance (%)", "Value": round(float(100.0 * closed_tickets["sla_met"].mean()), 2)},
        ]
    )

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        exec_kpis.to_excel(writer, sheet_name="Executive_KPIs", index=False)
        stockout_alerts.to_excel(writer, sheet_name="Stockout_Reorder_Alerts", index=False)
        vendor_perf.to_excel(writer, sheet_name="Vendor_OTIF_Spend", index=False)
        sla_summary.to_excel(writer, sheet_name="Operations_SLA_Summary", index=False)

    wb = openpyxl.load_workbook(output_path)
    for sheet_name in wb.sheetnames:
        _style_worksheet(wb[sheet_name])
    wb.save(output_path)

    logger.info("Executive Excel report exported to %s", output_path)
    return output_path
