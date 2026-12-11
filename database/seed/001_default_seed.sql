-- Industrial AI MailDesk - Default Seed Configuration
-- Seed: 001_default_seed.sql
-- Seeds default company structure, industrial product categories, email purpose categories,
-- acknowledgement templates, and default automation rules.

DO $$
DECLARE
    v_company_id UUID := '11111111-1111-1111-1111-111111111111';
    v_default_ack_id UUID;
BEGIN
    INSERT INTO public.companies (
        id, name, slug, website, contact_email, default_signature, ack_sender_display_name
    ) VALUES (
        v_company_id,
        'PTC Trade System',
        'ptc-trade-system',
        'https://ptctrade.example.com',
        'sales@ptctrade.example.com',
        E'Best regards,\nPTC Trade System\nIndustrial & Electrical Supply Division',
        'PTC Trade System'
    )
    ON CONFLICT (id) DO NOTHING;

    -- Default Industrial Product Categories (13)
    INSERT INTO public.email_categories (company_id, name, slug, category_type, color, is_system_default, sort_order)
    VALUES
        (v_company_id, 'Copper Products', 'copper-products', 'product', '#B45309', TRUE, 1),
        (v_company_id, 'Copper Wires', 'copper-wires', 'product', '#D97706', TRUE, 2),
        (v_company_id, 'Copper Cables', 'copper-cables', 'product', '#92400E', TRUE, 3),
        (v_company_id, 'Networking Products', 'networking-products', 'product', '#0F766E', TRUE, 4),
        (v_company_id, 'Network Switches', 'network-switches', 'product', '#0D9488', TRUE, 5),
        (v_company_id, 'Network Routers', 'network-routers', 'product', '#0284C7', TRUE, 6),
        (v_company_id, 'Ethernet Cables', 'ethernet-cables', 'product', '#0369A1', TRUE, 7),
        (v_company_id, 'Fiber Optic Cables', 'fiber-optic-cables', 'product', '#2563EB', TRUE, 8),
        (v_company_id, 'Electrical Products', 'electrical-products', 'product', '#4338CA', TRUE, 9),
        (v_company_id, 'Industrial Equipment', 'industrial-equipment', 'product', '#334155', TRUE, 10),
        (v_company_id, 'Accessories', 'accessories', 'product', '#475569', TRUE, 11),
        (v_company_id, 'General Enquiry', 'general-enquiry', 'product', '#64748B', TRUE, 12),
        (v_company_id, 'Other Products', 'other-products', 'product', '#6B7280', TRUE, 13)
    ON CONFLICT (company_id, category_type, slug) DO NOTHING;

    -- Default Email Purpose Categories (13)
    INSERT INTO public.email_categories (company_id, name, slug, category_type, color, is_system_default, auto_ack_enabled, sort_order)
    VALUES
        (v_company_id, 'Product Enquiry', 'product-enquiry', 'purpose', '#1D4ED8', TRUE, TRUE, 1),
        (v_company_id, 'Quotation Request', 'quotation-request', 'purpose', '#0F766E', TRUE, TRUE, 2),
        (v_company_id, 'Purchase Order', 'purchase-order', 'purpose', '#15803D', TRUE, TRUE, 3),
        (v_company_id, 'Order Confirmation', 'order-confirmation', 'purpose', '#16A34A', TRUE, TRUE, 4),
        (v_company_id, 'Payment Enquiry', 'payment-enquiry', 'purpose', '#CA8A04', TRUE, TRUE, 5),
        (v_company_id, 'Invoice', 'invoice', 'purpose', '#A16207', TRUE, FALSE, 6),
        (v_company_id, 'Shipping and Delivery', 'shipping-and-delivery', 'purpose', '#0284C7', TRUE, TRUE, 7),
        (v_company_id, 'Technical Support', 'technical-support', 'purpose', '#EA580C', TRUE, TRUE, 8),
        (v_company_id, 'Complaint', 'complaint', 'purpose', '#DC2626', TRUE, TRUE, 9),
        (v_company_id, 'Partnership', 'partnership', 'purpose', '#4F46E5', TRUE, TRUE, 10),
        (v_company_id, 'Follow-up', 'follow-up', 'purpose', '#475569', TRUE, FALSE, 11),
        (v_company_id, 'General Communication', 'general-communication', 'purpose', '#64748B', TRUE, TRUE, 12),
        (v_company_id, 'Spam', 'spam', 'purpose', '#991B1B', TRUE, FALSE, 13)
    ON CONFLICT (company_id, category_type, slug) DO NOTHING;

    -- Default & Category-Specific Acknowledgement Templates
    INSERT INTO public.email_templates (
        company_id, name, slug, template_type, category_match, purpose_match, subject_template, body_template, is_default, is_active
    ) VALUES
        (
            v_company_id,
            'Default Acknowledgement',
            'ack-default',
            'acknowledgement',
            NULL,
            NULL,
            'We Have Received Your Enquiry – {{company_display_name}}',
            E'Dear {{customer_greeting}},\n\nThank you for contacting {{company_display_name}}.\n\nWe have successfully received your email regarding {{enquiry_subject_phrase}}.\n\nOur team will review your message and get back to you shortly.\n\nThis is an automatic acknowledgement of receipt.\n\nBest regards,\n{{company_display_name}}',
            TRUE,
            TRUE
        ),
        (
            v_company_id,
            'Copper Product Enquiries',
            'ack-copper-products',
            'acknowledgement',
            'Copper Products',
            NULL,
            'We Have Received Your Enquiry – {{company_display_name}}',
            E'Dear {{customer_greeting}},\n\nThank you for contacting {{company_display_name}}.\n\nWe have successfully received your enquiry regarding {{product_phrase}}.\n\nOur copper & electrical sales team will review your requirements and get back to you shortly.\n\nThis is an automatic acknowledgement of receipt.\n\nBest regards,\n{{company_display_name}}',
            FALSE,
            TRUE
        ),
        (
            v_company_id,
            'Networking Product Enquiries',
            'ack-networking-products',
            'acknowledgement',
            'Networking Products',
            NULL,
            'We Have Received Your Enquiry – {{company_display_name}}',
            E'Dear {{customer_greeting}},\n\nThank you for contacting {{company_display_name}}.\n\nWe have successfully received your enquiry regarding {{product_phrase}}.\n\nOur networking equipment team will review your specifications and get back to you shortly.\n\nThis is an automatic acknowledgement of receipt.\n\nBest regards,\n{{company_display_name}}',
            FALSE,
            TRUE
        ),
        (
            v_company_id,
            'Quotation Requests',
            'ack-quotation-request',
            'acknowledgement',
            NULL,
            'Quotation Request',
            'Quotation Request Received – {{company_display_name}}',
            E'Dear {{customer_greeting}},\n\nThank you for contacting {{company_display_name}}.\n\nWe have successfully received your quotation request regarding {{product_phrase}}.\n\nOur commercial sales team will review your requirements and get back to you shortly.\n\nThis is an automatic acknowledgement of receipt.\n\nBest regards,\n{{company_display_name}}',
            FALSE,
            TRUE
        ),
        (
            v_company_id,
            'Purchase Orders',
            'ack-purchase-order',
            'acknowledgement',
            NULL,
            'Purchase Order',
            'Purchase Order Correspondence Received – {{company_display_name}}',
            E'Dear {{customer_greeting}},\n\nThank you for contacting {{company_display_name}}.\n\nWe have successfully received your purchase order correspondence.\n\nOur order processing team will review the details and confirm next steps with you shortly.\n\nThis is an automatic acknowledgement of receipt.\n\nBest regards,\n{{company_display_name}}',
            FALSE,
            TRUE
        ),
        (
            v_company_id,
            'Technical Support',
            'ack-technical-support',
            'acknowledgement',
            NULL,
            'Technical Support',
            'Technical Support Request Received – {{company_display_name}}',
            E'Dear {{customer_greeting}},\n\nThank you for contacting {{company_display_name}}.\n\nWe have successfully received your technical support request.\n\nOur engineering support team will review your message and respond shortly.\n\nThis is an automatic acknowledgement of receipt.\n\nBest regards,\n{{company_display_name}}',
            FALSE,
            TRUE
        ),
        (
            v_company_id,
            'Complaints',
            'ack-complaint',
            'acknowledgement',
            NULL,
            'Complaint',
            'We Have Received Your Feedback – {{company_display_name}}',
            E'Dear {{customer_greeting}},\n\nThank you for contacting {{company_display_name}}.\n\nWe have received your message and escalated it for priority review by our customer care and quality team.\n\nA representative will reach out to you shortly.\n\nThis is an automatic acknowledgement of receipt.\n\nBest regards,\n{{company_display_name}}',
            FALSE,
            TRUE
        ),
        (
            v_company_id,
            'Partnership Enquiries',
            'ack-partnership',
            'acknowledgement',
            NULL,
            'Partnership',
            'Partnership Enquiry Received – {{company_display_name}}',
            E'Dear {{customer_greeting}},\n\nThank you for contacting {{company_display_name}}.\n\nWe have received your partnership enquiry. Our business development team will review your message and respond shortly.\n\nThis is an automatic acknowledgement of receipt.\n\nBest regards,\n{{company_display_name}}',
            FALSE,
            TRUE
        )
    ON CONFLICT (company_id, slug) DO NOTHING;

    SELECT id INTO v_default_ack_id
    FROM public.email_templates
    WHERE company_id = v_company_id AND slug = 'ack-default'
    LIMIT 1;

    -- Default Automation Rule
    INSERT INTO public.automation_rules (
        company_id, name, description, is_active, priority_order, send_acknowledgement, template_id, require_human_review, escalate_if_urgent
    ) VALUES (
        v_company_id,
        'Default Customer Enquiry Acknowledgement',
        'Automatically acknowledge genuine customer enquiries when category permits.',
        TRUE,
        100,
        TRUE,
        v_default_ack_id,
        FALSE,
        TRUE
    )
    ON CONFLICT DO NOTHING;
END $$;
