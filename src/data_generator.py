"""Synthetic SAP/ERP data generator with realistic Master Data Management (MDM) defects."""

from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

from src.config import (
    EASTERN_PROVINCE_PLANTS,
    MATERIAL_CATEGORIES,
    RAW_DATA_DIR,
    SLA_PRIORITY_HOURS,
    ensure_directories,
)
from src.logger import get_logger

logger = get_logger(__name__)

VENDOR_PREFIXES: List[str] = [
    "Al-Sharqiya", "Gulf", "Arabian", "Dammam", "Jubail", "Khobar", "Dhahran",
    "Saudi", "Najd", "Eastern", "Petro", "Oasis", "Red Sea", "Al-Majd", "Al-Faisal",
]
VENDOR_SUFFIXES: List[str] = [
    "Industrial Supplies Co.", "Logistics & Trading LLC", "Engineering Services",
    "Tech Solutions", "Safety Equipment Ltd.", "Automation Systems", "Hardware Trading",
]
SAUDI_CITIES: List[str] = ["Dammam", "Jubail", "Al Khobar", "Dhahran", "Riyadh", "Jeddah"]


def _generate_vendors(rng: np.random.Generator, count: int = 80) -> pd.DataFrame:
    """Generate vendor master records with intentional duplicate VAT IDs and whitespace defects."""
    rows: List[Dict[str, object]] = []
    for idx in range(1, count + 1):
        vendor_id = f"VND-{idx:04d}"
        name = f"{rng.choice(VENDOR_PREFIXES)} {rng.choice(VENDOR_SUFFIXES)}"
        city = str(rng.choice(SAUDI_CITIES))
        vat_number = f"3{rng.integers(1000000000000, 9999999999999)}3"
        payment_terms = str(rng.choice(["NET30", "NET45", "NET60", "IMMEDIATE"]))
        lead_time_days = int(rng.integers(3, 22))
        rating = round(float(rng.uniform(3.2, 5.0)), 2)

        # Inject realistic MDM casing/whitespace anomalies
        if idx % 9 == 0:
            name = f"  {name.lower()}  "
        if idx % 14 == 0:
            payment_terms = payment_terms.lower()

        rows.append(
            {
                "vendor_id": vendor_id,
                "vendor_name": name,
                "vat_number": vat_number,
                "city": city,
                "country": "Saudi Arabia",
                "payment_terms": payment_terms,
                "avg_lead_time_days": lead_time_days,
                "vendor_rating": rating,
                "is_active": True,
            }
        )

    # Inject 5 duplicate vendor entries (same VAT number, slightly altered ID/name)
    for dup_idx in range(5):
        source = dict(rows[dup_idx * 10])
        source["vendor_id"] = f"VND-{count + dup_idx + 1:04d}"
        source["vendor_name"] = f"{str(source['vendor_name']).strip()} (DUP)"
        rows.append(source)

    return pd.DataFrame(rows)


def _generate_materials(rng: np.random.Generator, count: int = 240) -> pd.DataFrame:
    """Generate material master (SKU) records with occasional negative/null cost defects."""
    categories = list(MATERIAL_CATEGORIES.keys())
    uoms = ["EA", "BOX", "SET", "KG", "MTR", "PKT"]
    rows: List[Dict[str, object]] = []

    for idx in range(1, count + 1):
        category = str(rng.choice(categories))
        bounds = MATERIAL_CATEGORIES[category]
        std_cost = round(float(rng.uniform(bounds["min_cost"], bounds["max_cost"])), 2)
        safety_stock = int(rng.integers(10, 50))
        reorder_point = safety_stock + int(rng.integers(15, 60))

        # Inject realistic data quality defects
        if idx % 35 == 0:
            std_cost = -abs(std_cost)  # Invalid negative cost
        elif idx % 48 == 0:
            std_cost = float("nan")  # Missing cost

        sku = f"MAT-{idx:05d}"
        if idx % 20 == 0:
            sku = f" mat-{idx:05d} "  # Lowercase + whitespace

        rows.append(
            {
                "material_id": sku,
                "material_description": f"{category} Component #{idx:03d}",
                "category": category,
                "uom": str(rng.choice(uoms)),
                "standard_cost_sar": std_cost,
                "safety_stock": safety_stock,
                "reorder_point": reorder_point,
                "abc_class": str(rng.choice(["A", "B", "C"], p=[0.2, 0.3, 0.5])),
            }
        )

    return pd.DataFrame(rows)


def _generate_purchase_orders(
    rng: np.random.Generator,
    vendors_df: pd.DataFrame,
    materials_df: pd.DataFrame,
    count: int = 1200,
) -> pd.DataFrame:
    """Generate PO header/line records with realistic delivery delays and occasional orphan SKUs."""
    base_date = datetime(2026, 1, 1)
    valid_vendor_ids = vendors_df["vendor_id"].iloc[:80].tolist()
    valid_material_ids = [str(m).strip().upper() for m in materials_df["material_id"].tolist()]
    plant_codes = [p.plant_code for p in EASTERN_PROVINCE_PLANTS]

    rows: List[Dict[str, object]] = []
    for idx in range(1, count + 1):
        po_number = f"PO-2026-{idx:05d}"
        vendor_id = str(rng.choice(valid_vendor_ids))
        material_id = str(rng.choice(valid_material_ids))
        plant_code = str(rng.choice(plant_codes))

        order_date = base_date + timedelta(days=int(rng.integers(0, 320)))
        lead_days = int(rng.integers(4, 21))
        expected_date = order_date + timedelta(days=lead_days)

        status = str(rng.choice(["Received", "Received", "Received", "Partial", "Open", "Cancelled"], p=[0.65, 0.1, 0.05, 0.08, 0.09, 0.03]))
        ordered_qty = int(rng.integers(10, 250))

        if status == "Received":
            delay_days = int(rng.choice([-2, -1, 0, 0, 1, 2, 4, 7], p=[0.1, 0.15, 0.35, 0.1, 0.1, 0.1, 0.05, 0.05]))
            actual_date = (expected_date + timedelta(days=delay_days)).strftime("%Y-%m-%d")
            received_qty = ordered_qty if rng.random() > 0.08 else max(1, ordered_qty - int(rng.integers(1, 10)))
        elif status == "Partial":
            actual_date = (expected_date + timedelta(days=int(rng.integers(0, 5)))).strftime("%Y-%m-%d")
            received_qty = max(1, int(ordered_qty * float(rng.uniform(0.4, 0.85))))
        else:
            actual_date = None
            received_qty = 0

        unit_price = round(float(rng.uniform(25.0, 4800.0)), 2)

        # Inject occasional DQ defects: orphaned SKU or negative quantity
        if idx % 150 == 0:
            material_id = "MAT-99999"  # Orphan SKU
        if idx % 220 == 0:
            ordered_qty = -10  # Invalid negative quantity

        rows.append(
            {
                "po_number": po_number,
                "vendor_id": vendor_id,
                "material_id": material_id,
                "plant_code": plant_code,
                "order_date": order_date.strftime("%Y-%m-%d"),
                "expected_delivery_date": expected_date.strftime("%Y-%m-%d"),
                "actual_delivery_date": actual_date,
                "ordered_qty": ordered_qty,
                "received_qty": received_qty,
                "unit_price_sar": unit_price,
                "po_status": status,
            }
        )

    return pd.DataFrame(rows)


def _generate_inventory_movements(
    rng: np.random.Generator,
    materials_df: pd.DataFrame,
    count: int = 4200,
) -> pd.DataFrame:
    """Generate SAP-style Goods Receipt (101), Goods Issue (201), and Transfer (301) movements."""
    base_date = datetime(2026, 1, 1)
    valid_materials = [str(m).strip().upper() for m in materials_df["material_id"].tolist()]
    plant_codes = [p.plant_code for p in EASTERN_PROVINCE_PLANTS]

    rows: List[Dict[str, object]] = []
    # Seed initial stock receipts so plants start with realistic inventory
    mov_idx = 1
    for plant_code in plant_codes:
        for mat_id in valid_materials:
            rows.append(
                {
                    "movement_id": f"MOV-{mov_idx:06d}",
                    "movement_date": "2026-01-02",
                    "plant_code": plant_code,
                    "material_id": mat_id,
                    "movement_type": "GR_101",
                    "quantity": int(rng.integers(45, 160)),
                    "reference_doc": f"INIT-{plant_code}",
                }
            )
            mov_idx += 1

    # Generate ongoing daily GR/GI/Transfer movements
    remaining = max(0, count - len(rows))
    for _ in range(remaining):
        mov_type = str(rng.choice(["GR_101", "GI_201", "TR_301"], p=[0.42, 0.48, 0.10]))
        qty = int(rng.integers(5, 65)) if mov_type == "GR_101" else -int(rng.integers(2, 45))
        mov_date = base_date + timedelta(days=int(rng.integers(2, 330)))

        # Inject occasional future-dated movement defect
        if mov_idx % 310 == 0:
            mov_date = datetime(2028, 5, 15)

        rows.append(
            {
                "movement_id": f"MOV-{mov_idx:06d}",
                "movement_date": mov_date.strftime("%Y-%m-%d"),
                "plant_code": str(rng.choice(plant_codes)),
                "material_id": str(rng.choice(valid_materials)),
                "movement_type": mov_type,
                "quantity": qty,
                "reference_doc": f"DOC-{rng.integers(10000, 99999)}",
            }
        )
        mov_idx += 1

    return pd.DataFrame(rows)


def _generate_operations_tickets(rng: np.random.Generator, count: int = 900) -> pd.DataFrame:
    """Generate ITSM & ERP Operations support tickets with SLA targets."""
    base_date = datetime(2026, 1, 1)
    plant_codes = [p.plant_code for p in EASTERN_PROVINCE_PLANTS]
    categories = ["ERP Access & Roles", "GR/GI Posting Error", "Scanner / Barcode Issue", "Stock Discrepancy", "PO Approval Delay"]
    priorities = list(SLA_PRIORITY_HOURS.keys())

    rows: List[Dict[str, object]] = []
    for idx in range(1, count + 1):
        priority = str(rng.choice(priorities, p=[0.10, 0.25, 0.45, 0.20]))
        sla_hours = SLA_PRIORITY_HOURS[priority]
        created_at = base_date + timedelta(
            days=int(rng.integers(0, 325)),
            hours=int(rng.integers(7, 18)),
            minutes=int(rng.integers(0, 60)),
        )
        # 85% within SLA, 15% breached
        if rng.random() < 0.85:
            resolution_hours = round(float(rng.uniform(0.5, sla_hours * 0.95)), 2)
        else:
            resolution_hours = round(float(rng.uniform(sla_hours * 1.05, sla_hours * 2.4)), 2)

        resolved_at = created_at + timedelta(hours=resolution_hours)
        status = "Closed" if idx % 25 != 0 else "Open"
        if idx % 30 == 0:
            status = "closed"  # Casing inconsistency

        rows.append(
            {
                "ticket_id": f"INC-{idx:05d}",
                "plant_code": str(rng.choice(plant_codes)),
                "ticket_category": str(rng.choice(categories)),
                "priority": priority,
                "created_at": created_at.strftime("%Y-%m-%d %H:%M:%S"),
                "resolved_at": resolved_at.strftime("%Y-%m-%d %H:%M:%S") if status.lower() == "closed" else None,
                "sla_target_hours": sla_hours,
                "resolution_hours": resolution_hours if status.lower() == "closed" else None,
                "ticket_status": status,
            }
        )

    return pd.DataFrame(rows)


def generate_all_raw_datasets(seed: int = 42, output_dir: Path = RAW_DATA_DIR) -> Dict[str, Path]:
    """Generate all raw ERP CSV datasets and return their file paths."""
    ensure_directories()
    output_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    logger.info("Generating synthetic Eastern Province ERP datasets (seed=%d)...", seed)

    vendors_df = _generate_vendors(rng)
    materials_df = _generate_materials(rng)
    po_df = _generate_purchase_orders(rng, vendors_df, materials_df)
    movements_df = _generate_inventory_movements(rng, materials_df)
    tickets_df = _generate_operations_tickets(rng)

    outputs: Dict[str, Path] = {
        "vendors": output_dir / "vendors.csv",
        "materials": output_dir / "materials_master.csv",
        "purchase_orders": output_dir / "purchase_orders.csv",
        "inventory_movements": output_dir / "inventory_movements.csv",
        "operations_tickets": output_dir / "operations_tickets.csv",
    }

    vendors_df.to_csv(outputs["vendors"], index=False)
    materials_df.to_csv(outputs["materials"], index=False)
    po_df.to_csv(outputs["purchase_orders"], index=False)
    movements_df.to_csv(outputs["inventory_movements"], index=False)
    tickets_df.to_csv(outputs["operations_tickets"], index=False)

    logger.info(
        "Raw datasets generated: vendors=%d, materials=%d, POs=%d, movements=%d, tickets=%d",
        len(vendors_df),
        len(materials_df),
        len(po_df),
        len(movements_df),
        len(tickets_df),
    )
    return outputs
