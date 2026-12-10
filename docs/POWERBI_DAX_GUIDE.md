# Power BI Desktop Setup & DAX Measures Guide

## 1. Connect to SQL Server 2022
1. Open **Power BI Desktop**.
2. Click **Get Data** -> **SQL Server**.
3. Enter:
   - **Server:** `localhost`
   - **Database:** `EnterpriseERP_BI`
   - **Data Connectivity Mode:** `Import`
4. Select these tables and views:
   - `dim_plants`, `dim_vendors`, `dim_materials`
   - `fact_purchase_orders`, `fact_inventory_movements`, `fact_operations_tickets`
   - `vw_inventory_stock_on_hand`, `vw_stockout_and_reorder_alerts`, `vw_vendor_otif_performance`, `vw_operations_sla_metrics`

---

## 2. Core DAX Measures

Create a dedicated `_Measures` table (Enter Data -> blank table) and add:

```dax
Total Inventory Value (SAR) =
SUM(vw_inventory_stock_on_hand[inventory_value_sar])

Total Stock On Hand =
SUM(vw_inventory_stock_on_hand[stock_on_hand])

Stockout & Reorder Alerts =
COUNTROWS(vw_stockout_and_reorder_alerts)

Total Procurement Spend (SAR) =
SUMX(
    fact_purchase_orders,
    fact_purchase_orders[ordered_qty] * fact_purchase_orders[unit_price_sar]
)

Vendor OTIF % =
DIVIDE(
    CALCULATE(
        COUNTROWS(fact_purchase_orders),
        fact_purchase_orders[po_status] = "Received",
        FILTER(
            fact_purchase_orders,
            fact_purchase_orders[actual_delivery_date] <= fact_purchase_orders[expected_delivery_date]
                && fact_purchase_orders[received_qty] >= fact_purchase_orders[ordered_qty]
        )
    ),
    CALCULATE(
        COUNTROWS(fact_purchase_orders),
        fact_purchase_orders[po_status] IN {"Received", "Partial"}
    ),
    0
)

SLA Compliance % =
DIVIDE(
    CALCULATE(
        COUNTROWS(fact_operations_tickets),
        fact_operations_tickets[ticket_status] = "Closed",
        fact_operations_tickets[sla_met] = TRUE()
    ),
    CALCULATE(
        COUNTROWS(fact_operations_tickets),
        fact_operations_tickets[ticket_status] = "Closed"
    ),
    0
)
```

---

## 3. Recommended 3-Page Dashboard Layout

1. **Page 1 — Executive Operations Overview**
   - KPI Cards: `Total Inventory Value (SAR)`, `Total Procurement Spend (SAR)`, `Vendor OTIF %`, `SLA Compliance %`, `Stockout & Reorder Alerts`.
   - Clustered Bar Chart: Inventory Value by `plant_name` (Dammam, Jubail, Al Khobar, Dhahran).
   - Line Chart: Daily GR vs. GI Movement Trends (`vw_daily_movement_trends`).
2. **Page 2 — Inventory & Stockout Risk**
   - Matrix / Table: `vw_stockout_and_reorder_alerts` conditionally formatted by `stock_health_status`.
   - Donut Chart: Inventory Value by `category` and `abc_class`.
3. **Page 3 — Procurement & Operations SLA**
   - Scatter Plot / Bar Chart: Top Vendors by Spend vs. `otif_pct`.
   - Stacked Bar Chart: Operations Tickets by `priority` & `sla_compliance_pct`.
