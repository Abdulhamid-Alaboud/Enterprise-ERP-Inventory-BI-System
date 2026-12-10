/*
===============================================================================
  Project: Enterprise ERP Inventory & Operations BI System
  Script:  02_views_kpis.sql
  Target:  Microsoft SQL Server 2022
  Purpose: Analytical BI views for Power BI Desktop & Executive Reporting
===============================================================================
*/

USE EnterpriseERP_BI;
GO

-- 1. Current Stock-on-Hand (SOH) & Inventory Valuation by Plant and Material
CREATE OR ALTER VIEW dbo.vw_inventory_stock_on_hand AS
SELECT
    p.plant_code,
    p.plant_name,
    p.city,
    m.material_id,
    m.material_description,
    m.category,
    m.abc_class,
    m.uom,
    m.standard_cost_sar,
    m.safety_stock,
    m.reorder_point,
    COALESCE(SUM(im.quantity), 0) AS stock_on_hand,
    CAST(COALESCE(SUM(im.quantity), 0) * m.standard_cost_sar AS DECIMAL(18, 2)) AS inventory_value_sar,
    CASE
        WHEN COALESCE(SUM(im.quantity), 0) <= 0 THEN 'Stockout'
        WHEN COALESCE(SUM(im.quantity), 0) <= m.safety_stock THEN 'Critical (Below Safety)'
        WHEN COALESCE(SUM(im.quantity), 0) <= m.reorder_point THEN 'Reorder Needed'
        ELSE 'Healthy'
    END AS stock_health_status
FROM dbo.dim_plants p
CROSS JOIN dbo.dim_materials m
LEFT JOIN dbo.fact_inventory_movements im
    ON p.plant_code = im.plant_code
    AND m.material_id = im.material_id
GROUP BY
    p.plant_code, p.plant_name, p.city,
    m.material_id, m.material_description, m.category, m.abc_class,
    m.uom, m.standard_cost_sar, m.safety_stock, m.reorder_point;
GO

-- 2. Actionable Stockout & Reorder Alerts
CREATE OR ALTER VIEW dbo.vw_stockout_and_reorder_alerts AS
SELECT
    plant_code,
    plant_name,
    city,
    material_id,
    material_description,
    category,
    abc_class,
    stock_on_hand,
    safety_stock,
    reorder_point,
    (reorder_point - stock_on_hand) AS units_below_reorder,
    stock_health_status
FROM dbo.vw_inventory_stock_on_hand
WHERE stock_health_status IN ('Stockout', 'Critical (Below Safety)', 'Reorder Needed');
GO

-- 3. Vendor On-Time In-Full (OTIF) & Procurement Spend Performance
CREATE OR ALTER VIEW dbo.vw_vendor_otif_performance AS
SELECT
    v.vendor_id,
    v.vendor_name,
    v.city AS vendor_city,
    v.payment_terms,
    v.vendor_rating,
    COUNT(po.po_number) AS total_pos,
    SUM(CASE WHEN po.po_status = 'Received' THEN 1 ELSE 0 END) AS completed_pos,
    CAST(SUM(po.ordered_qty * po.unit_price_sar) AS DECIMAL(18, 2)) AS total_po_spend_sar,
    CAST(
        100.0 * SUM(
            CASE
                WHEN po.po_status = 'Received'
                     AND po.actual_delivery_date <= po.expected_delivery_date
                     AND po.received_qty >= po.ordered_qty
                THEN 1 ELSE 0
            END
        ) / NULLIF(SUM(CASE WHEN po.po_status IN ('Received', 'Partial') THEN 1 ELSE 0 END), 0)
        AS DECIMAL(5, 2)
    ) AS otif_pct,
    AVG(
        CASE
            WHEN po.actual_delivery_date IS NOT NULL
            THEN DATEDIFF(DAY, po.expected_delivery_date, po.actual_delivery_date)
            ELSE NULL
        END
    ) AS avg_delivery_variance_days
FROM dbo.dim_vendors v
LEFT JOIN dbo.fact_purchase_orders po
    ON v.vendor_id = po.vendor_id
GROUP BY
    v.vendor_id, v.vendor_name, v.city, v.payment_terms, v.vendor_rating;
GO

-- 4. Operations & ITSM SLA Compliance Metrics
CREATE OR ALTER VIEW dbo.vw_operations_sla_metrics AS
SELECT
    p.plant_code,
    p.plant_name,
    p.city,
    t.ticket_category,
    t.priority,
    COUNT(t.ticket_id) AS total_tickets,
    SUM(CASE WHEN t.ticket_status = 'Closed' THEN 1 ELSE 0 END) AS closed_tickets,
    SUM(CASE WHEN t.ticket_status = 'Closed' AND t.sla_met = 1 THEN 1 ELSE 0 END) AS sla_met_count,
    SUM(CASE WHEN t.ticket_status = 'Closed' AND t.sla_met = 0 THEN 1 ELSE 0 END) AS sla_breached_count,
    CAST(
        100.0 * SUM(CASE WHEN t.ticket_status = 'Closed' AND t.sla_met = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN t.ticket_status = 'Closed' THEN 1 ELSE 0 END), 0)
        AS DECIMAL(5, 2)
    ) AS sla_compliance_pct,
    CAST(AVG(t.resolution_hours) AS DECIMAL(8, 2)) AS avg_resolution_hours
FROM dbo.fact_operations_tickets t
INNER JOIN dbo.dim_plants p
    ON t.plant_code = p.plant_code
GROUP BY
    p.plant_code, p.plant_name, p.city, t.ticket_category, t.priority;
GO

-- 5. Daily Inventory Movement Trends
CREATE OR ALTER VIEW dbo.vw_daily_movement_trends AS
SELECT
    im.movement_date,
    im.plant_code,
    p.plant_name,
    im.movement_type,
    COUNT(im.movement_id) AS movement_count,
    SUM(ABS(im.quantity)) AS total_units_moved
FROM dbo.fact_inventory_movements im
INNER JOIN dbo.dim_plants p
    ON im.plant_code = p.plant_code
GROUP BY
    im.movement_date, im.plant_code, p.plant_name, im.movement_type;
GO
