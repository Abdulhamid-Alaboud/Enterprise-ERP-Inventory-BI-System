/*
===============================================================================
  Project: Enterprise ERP Inventory & Operations BI System
  Script:  01_schema.sql
  Target:  Microsoft SQL Server 2022
  Purpose: Create normalized Star/Relational schema with PKs, FKs, & Indexes
===============================================================================
*/

IF DB_ID('EnterpriseERP_BI') IS NULL
BEGIN
    CREATE DATABASE EnterpriseERP_BI;
END;
GO

USE EnterpriseERP_BI;
GO

-- Drop fact tables first to respect foreign key constraints
IF OBJECT_ID('dbo.fact_operations_tickets', 'U') IS NOT NULL DROP TABLE dbo.fact_operations_tickets;
IF OBJECT_ID('dbo.fact_inventory_movements', 'U') IS NOT NULL DROP TABLE dbo.fact_inventory_movements;
IF OBJECT_ID('dbo.fact_purchase_orders', 'U') IS NOT NULL DROP TABLE dbo.fact_purchase_orders;
IF OBJECT_ID('dbo.dim_materials', 'U') IS NOT NULL DROP TABLE dbo.dim_materials;
IF OBJECT_ID('dbo.dim_vendors', 'U') IS NOT NULL DROP TABLE dbo.dim_vendors;
IF OBJECT_ID('dbo.dim_plants', 'U') IS NOT NULL DROP TABLE dbo.dim_plants;
GO

CREATE TABLE dbo.dim_plants (
    plant_code  VARCHAR(20)  NOT NULL PRIMARY KEY,
    plant_name  NVARCHAR(100) NOT NULL,
    city        NVARCHAR(60)  NOT NULL,
    region      NVARCHAR(60)  NOT NULL,
    plant_type  NVARCHAR(60)  NOT NULL
);
GO

CREATE TABLE dbo.dim_vendors (
    vendor_id           VARCHAR(20)   NOT NULL PRIMARY KEY,
    vendor_name         NVARCHAR(150) NOT NULL,
    vat_number          VARCHAR(30)   NOT NULL UNIQUE,
    city                NVARCHAR(60)  NOT NULL,
    country             NVARCHAR(60)  NOT NULL,
    payment_terms       VARCHAR(20)   NOT NULL,
    avg_lead_time_days  INT           NOT NULL CHECK (avg_lead_time_days > 0),
    vendor_rating       DECIMAL(3, 2) NOT NULL CHECK (vendor_rating BETWEEN 0 AND 5),
    is_active           BIT           NOT NULL DEFAULT 1
);
GO

CREATE TABLE dbo.dim_materials (
    material_id           VARCHAR(20)    NOT NULL PRIMARY KEY,
    material_description  NVARCHAR(200)  NOT NULL,
    category              NVARCHAR(80)   NOT NULL,
    uom                   VARCHAR(10)    NOT NULL,
    standard_cost_sar     DECIMAL(12, 2) NOT NULL CHECK (standard_cost_sar > 0),
    safety_stock          INT            NOT NULL CHECK (safety_stock >= 0),
    reorder_point         INT            NOT NULL CHECK (reorder_point >= 0),
    abc_class             CHAR(1)        NOT NULL CHECK (abc_class IN ('A', 'B', 'C'))
);
GO

CREATE TABLE dbo.fact_purchase_orders (
    po_number               VARCHAR(25)    NOT NULL PRIMARY KEY,
    vendor_id               VARCHAR(20)    NOT NULL,
    material_id             VARCHAR(20)    NOT NULL,
    plant_code              VARCHAR(20)    NOT NULL,
    order_date              DATE           NOT NULL,
    expected_delivery_date  DATE           NOT NULL,
    actual_delivery_date    DATE           NULL,
    ordered_qty             INT            NOT NULL CHECK (ordered_qty > 0),
    received_qty            INT            NOT NULL CHECK (received_qty >= 0),
    unit_price_sar          DECIMAL(12, 2) NOT NULL CHECK (unit_price_sar > 0),
    po_status               VARCHAR(20)    NOT NULL,
    CONSTRAINT FK_PO_Vendor   FOREIGN KEY (vendor_id)   REFERENCES dbo.dim_vendors(vendor_id),
    CONSTRAINT FK_PO_Material FOREIGN KEY (material_id) REFERENCES dbo.dim_materials(material_id),
    CONSTRAINT FK_PO_Plant    FOREIGN KEY (plant_code)  REFERENCES dbo.dim_plants(plant_code)
);
GO

CREATE TABLE dbo.fact_inventory_movements (
    movement_id     VARCHAR(25) NOT NULL PRIMARY KEY,
    movement_date   DATE        NOT NULL,
    plant_code      VARCHAR(20) NOT NULL,
    material_id     VARCHAR(20) NOT NULL,
    movement_type   VARCHAR(15) NOT NULL,
    quantity        INT         NOT NULL,
    reference_doc   VARCHAR(40) NOT NULL,
    CONSTRAINT FK_Mov_Plant    FOREIGN KEY (plant_code)  REFERENCES dbo.dim_plants(plant_code),
    CONSTRAINT FK_Mov_Material FOREIGN KEY (material_id) REFERENCES dbo.dim_materials(material_id)
);
GO

CREATE TABLE dbo.fact_operations_tickets (
    ticket_id         VARCHAR(20)   NOT NULL PRIMARY KEY,
    plant_code        VARCHAR(20)   NOT NULL,
    ticket_category   NVARCHAR(80)  NOT NULL,
    priority          VARCHAR(20)   NOT NULL,
    created_at        DATETIME2     NOT NULL,
    resolved_at       DATETIME2     NULL,
    sla_target_hours  INT           NOT NULL,
    resolution_hours  DECIMAL(8, 2) NULL,
    ticket_status     VARCHAR(20)   NOT NULL,
    sla_met           BIT           NOT NULL DEFAULT 0,
    CONSTRAINT FK_Ticket_Plant FOREIGN KEY (plant_code) REFERENCES dbo.dim_plants(plant_code)
);
GO

-- Performance Indexes for Power BI & Analytical Queries
CREATE NONCLUSTERED INDEX IX_PO_Vendor_Date     ON dbo.fact_purchase_orders (vendor_id, order_date);
CREATE NONCLUSTERED INDEX IX_PO_Plant_Material  ON dbo.fact_purchase_orders (plant_code, material_id);
CREATE NONCLUSTERED INDEX IX_Mov_Plant_Material ON dbo.fact_inventory_movements (plant_code, material_id, movement_date);
CREATE NONCLUSTERED INDEX IX_Tickets_Plant_SLA  ON dbo.fact_operations_tickets (plant_code, priority, sla_met);
GO
