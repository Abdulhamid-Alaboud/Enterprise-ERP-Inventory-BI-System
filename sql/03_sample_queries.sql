/*
===============================================================================
  Project: Enterprise ERP Inventory & Operations BI System
  Script:  03_sample_queries.sql
  Purpose: Interview-ready T-SQL analytical queries (CTEs, Window Functions)
===============================================================================
*/

USE EnterpriseERP_BI;
GO

-- 1. Top 10 Vendors by Spend with OTIF Rank (Window Function)
SELECT TOP 10
    vendor_id,
    vendor_name,
    total_pos,
    total_po_spend_sar,
    otif_pct,
    RANK() OVER (ORDER BY otif_pct DESC, total_po_spend_sar DESC) AS otif_rank
FROM dbo.vw_vendor_otif_performance
WHERE total_pos > 0
ORDER BY total_po_spend_sar DESC;
GO

-- 2. Plant-Level Inventory Value & Stockout Exposure Summary
SELECT
    plant_code,
    plant_name,
    COUNT(*) AS total_sku_locations,
    SUM(CASE WHEN stock_health_status = 'Stockout' THEN 1 ELSE 0 END) AS stockout_count,
    SUM(CASE WHEN stock_health_status = 'Critical (Below Safety)' THEN 1 ELSE 0 END) AS critical_count,
    SUM(CASE WHEN stock_health_status = 'Reorder Needed' THEN 1 ELSE 0 END) AS reorder_count,
    CAST(SUM(inventory_value_sar) AS DECIMAL(18, 2)) AS total_inventory_value_sar
FROM dbo.vw_inventory_stock_on_hand
GROUP BY plant_code, plant_name
ORDER BY total_inventory_value_sar DESC;
GO

-- 3. SLA Compliance by Priority & Plant (CTE)
WITH PrioritySummary AS (
    SELECT
        plant_name,
        priority,
        SUM(total_tickets) AS tickets,
        SUM(sla_met_count) AS met,
        SUM(sla_breached_count) AS breached
    FROM dbo.vw_operations_sla_metrics
    GROUP BY plant_name, priority
)
SELECT
    plant_name,
    priority,
    tickets,
    met,
    breached,
    CAST(100.0 * met / NULLIF(met + breached, 0) AS DECIMAL(5, 2)) AS sla_pct
FROM PrioritySummary
ORDER BY plant_name, priority;
GO
