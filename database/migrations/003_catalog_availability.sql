-- Migration: 003_catalog_availability.sql
-- Adds stock availability status, stock quantity, and lead time to product_catalog.

ALTER TABLE public.product_catalog
    ADD COLUMN IF NOT EXISTS availability_status TEXT NOT NULL DEFAULT 'in_stock'
        CHECK (availability_status IN ('in_stock', 'low_stock', 'out_of_stock', 'made_to_order')),
    ADD COLUMN IF NOT EXISTS stock_quantity INTEGER,
    ADD COLUMN IF NOT EXISTS lead_time TEXT;
