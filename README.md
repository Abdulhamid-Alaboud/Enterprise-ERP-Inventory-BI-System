# Enterprise ERP Inventory & Operations BI System

![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![SQL Server](https://img.shields.io/badge/SQL%20Server-2022-CC2927)
![Power BI](https://img.shields.io/badge/Power%20BI-Desktop-F2C811)
![Excel](https://img.shields.io/badge/Excel-OpenPyXL-217346)

An end-to-end **Enterprise Resource Planning (ERP) Inventory, Procurement, and Operations Business Intelligence** pipeline modeled after industrial operations in Saudi Arabia's Eastern Province (Dammam, Khobar, Jubail, and Dhahran).

The system simulates realistic SAP/ERP master and transactional data—complete with intentional Master Data Management (MDM) anomalies—cleans and audits the data in Python, loads it into a normalized **Microsoft SQL Server 2022** star/relational schema with analytical KPI views, and feeds an executive **Power BI** dashboard and **Excel** operational workbook.

---

## Power BI Dashboard Preview

### 1. Executive Operations Overview
![Executive Operations Overview](docs/screenshots/01_executive_overview.png)

*Interactive cross-filtering by plant (`Al Khobar Commercial Store`):*
![Executive Operations Overview - Filtered](docs/screenshots/01b_executive_overview_filtered.jpg)

### 2. Inventory Valuation & Stockout Risk
![Inventory Valuation & Stockout Risk](docs/screenshots/02_inventory_stockout_risk.jpg)

### 3. Procurement & Operations SLA
![Procurement & Operations SLA](docs/screenshots/03_procurement_operations_sla.jpg)

---

## Architecture

```mermaid
flowchart TD
    A["1. ERP Data Generator<br/>(SAP-style Raw Extracts + MDM Defects)"] -->|data/raw/*.csv| B["2. Python MDM & DQ Engine<br/>(Deduplication, Standardization, Validation)"]
    B -->|data/quality/*| Q["DQ Audit Report & Quarantine<br/>(dq_audit_report.json, quarantined_records.csv)"]
    B -->|data/clean/*.csv| C["3. SQL Server 2022 Loader<br/>(EnterpriseERP_BI: Star Schema + KPI Views)"]
    B -->|data/clean/*.csv| D["4. Excel Reporter<br/>(ERP_Inventory_Operations_Report.xlsx)"]
    C -->|Import Mode + DAX| E["5. Power BI Desktop<br/>(3-Page Interactive Executive Dashboard)"]
```

---

## Project Structure

```text
Enterprise-ERP-Inventory-BI-System/
├── data/
│   ├── raw/                  # Raw ERP extracts with intentional data quality defects
│   ├── clean/                # MDM-standardized & validated datasets
│   ├── quality/              # DQ audit JSON report & quarantined records CSV
│   └── exports/              # Formatted multi-sheet Excel executive report
├── docs/
│   ├── POWERBI_DAX_GUIDE.md  # Data model relationships, DAX measures & dashboard layout
│   └── screenshots/          # SSMS & Power BI dashboard screenshots
├── sql/
│   ├── 01_schema.sql         # Normalized SQL Server 2022 schema (PKs, FKs, Indexes)
│   ├── 02_views_kpis.sql     # Pre-aggregated BI views (SOH, OTIF, SLA, ABC spend)
│   └── 03_sample_queries.sql # Analytical T-SQL queries (CTEs, Window Functions)
├── src/
│   ├── config.py             # Centralized paths, plant codes, and DB settings
│   ├── logger.py             # Structured console & file logging
│   ├── data_generator.py     # Synthetic ERP data generator (SAR currency, Saudi plants)
│   ├── mdm_cleaner.py        # Deduplication, standardization, & referential DQ checks
│   ├── db_loader.py          # SQLAlchemy + pyodbc SQL Server loader
│   ├── excel_reporter.py     # Executive Excel workbook generator
│   └── pipeline.py           # CLI orchestrator
├── tests/                    # Pytest unit & integration tests
├── requirements.txt
└── README.md
```

---

## Key Business & Technical Capabilities

- **Master Data Management (MDM) & Data Quality:**
  - Detects and deduplicates vendor records with inconsistent casing, whitespace, and duplicate VAT/Tax IDs.
  - Quarantines invalid transactions (negative unit costs, orphaned SKUs, invalid GR/GI dates) with a full JSON audit trail.
- **SQL Server 2022 Data Warehouse Layer:**
  - Normalized dimensions (`dim_plants`, `dim_vendors`, `dim_materials`) and fact tables (`fact_purchase_orders`, `fact_inventory_movements`, `fact_operations_tickets`).
  - Analytical views for **Stock-on-Hand (SOH)**, **Stockout & Reorder Alerts**, **Vendor On-Time In-Full (OTIF)**, and **ITSM/Operations SLA Compliance**.
- **Power BI & Executive Excel Reporting:**
  - Ready-to-connect SQL Server views + documented DAX measures (`docs/POWERBI_DAX_GUIDE.md`).
  - Automated multi-sheet Excel summary workbook for non-technical stakeholders.

---

## Quick Start

### 1. Install Dependencies
```powershell
py -m pip install -r requirements.txt
```

### 2. Run the Full End-to-End Pipeline
```powershell
py -m src.pipeline --all
```
Optional flags:
- `--generate`: Generate raw ERP CSVs only.
- `--clean`: Run MDM & Data Quality pipeline only.
- `--load-db`: Initialize SQL Server schema, load clean data, and create KPI views.
- `--export-excel`: Generate the formatted Excel report.

### 3. Run Automated Tests
```powershell
py -m pytest -v
```

### 4. Connect Power BI Desktop
1. Open **Power BI Desktop** -> **Get Data** -> **SQL Server**.
2. Server: `localhost` | Database: `EnterpriseERP_BI`.
3. Select the analytical views (`vw_*`) and dimension/fact tables, then follow `docs/POWERBI_DAX_GUIDE.md`.

---

## Dashboard Preview

*(Add screenshots of your Power BI dashboard and SSMS views in `docs/screenshots/` after connecting Power BI Desktop.)*
