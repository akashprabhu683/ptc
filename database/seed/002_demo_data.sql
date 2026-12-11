-- Industrial AI MailDesk - SAMPLE / DEMO DATASET (Development Only)
-- Seed: 002_demo_data.sql
-- CLEARLY MARKED SAMPLE DATA: Never automatically loaded in production.
-- Provides realistic industrial product catalog items and sample B2B enquiries
-- so developers can test dashboard UI, quotations, and RBAC locally.

-- Note: For local development, the backend seed CLI (`python -m app.seed_demo`)
-- creates properly hashed demo user accounts (Owner, Manager, Employee) and
-- optional sample records clearly labeled with `[SAMPLE]` metadata.
-- Refer to backend/app/seed_demo.py for executable local demo seeding.

INSERT INTO public.product_catalog (
    company_id, sku, name, category, specifications, unit, verified_unit_price, currency, moq, in_stock
) VALUES
    ('11111111-1111-1111-1111-111111111111', 'CU-WIRE-2.5MM', 'Electrolytic Bare Copper Wire 2.5mm', 'Copper Wires', '99.97% pure Cu, Annealed, IEC 60228', 'kg', 10.85, 'USD', 100, TRUE),
    ('11111111-1111-1111-1111-111111111111', 'CU-CBL-4C-16', 'Armoured 4-Core Copper Power Cable 16mm2', 'Copper Cables', 'XLPE Insulated, PVC Sheathed, 0.6/1kV', 'meter', 14.20, 'USD', 500, TRUE),
    ('11111111-1111-1111-1111-111111111111', 'NET-SW-24G-POE', 'Managed 24-Port Gigabit PoE+ Industrial Switch', 'Network Switches', '24x 1G PoE+, 4x 10G SFP+, 370W budget, DIN/Rack', 'unit', 385.00, 'USD', 5, TRUE),
    ('11111111-1111-1111-1111-111111111111', 'NET-CAT6A-305', 'Cat6A Shielded Ethernet Cable S/FTP 305m', 'Ethernet Cables', '23AWG Solid Copper, LSZH Jacket, 500MHz', 'box', 195.00, 'USD', 10, TRUE),
    ('11111111-1111-1111-1111-111111111111', 'NET-FO-SM-12C', '12-Core Single-Mode Outdoor Fiber Optic Cable', 'Fiber Optic Cables', 'OS2 9/125um, Corrugated Steel Tape Armoured', 'meter', 1.45, 'USD', 1000, TRUE)
ON CONFLICT (company_id, sku) DO NOTHING;
