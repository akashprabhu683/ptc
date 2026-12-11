"""
Development-only Demo Dataset Seeder (`python -m app.seed_demo`).
Creates a clearly marked SAMPLE company, RBAC users (Owner, Manager, Employee),
verified product catalog items, and sample industrial enquiries for local testing.
"""

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models import (
    Company,
    Customer,
    Email,
    EmailAccount,
    EmailClassification,
    EmailReply,
    EmailThread,
    Employee,
    ProductCatalogItem,
    Profile,
    QuotationRequest,
)
from app.services.seed_company import seed_company_defaults


def seed_demo() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        existing = db.query(Company).filter(Company.slug == "ptc-trade-system").first()
        if existing:
            print("Demo company 'PTC Trade System' already exists. Skipping.")
            return

        company = Company(
            name="PTC Trade System",
            slug="ptc-trade-system",
            website="https://ptctrade.example.com",
            contact_email="sales@ptctrade.example.com",
            contact_phone="+1-555-0194",
            address="Industrial Supply Hub, Plot 42, Sector B",
            default_signature="Best regards,\nPTC Trade System\nIndustrial & Electrical Supply Division",
            ack_sender_display_name="PTC Trade System",
        )
        db.add(company)
        db.flush()
        seed_company_defaults(db, company)

        # Users: Owner, Manager, Employee
        users = [
            ("owner@ptctrade.example.com", "Arjun Mehta", "owner", "Executive", "Company Owner", "OwnerPass123!"),
            ("manager@ptctrade.example.com", "Priya Nair", "manager", "Sales Operations", "Sales Manager", "ManagerPass123!"),
            ("employee@ptctrade.example.com", "Rohan Verma", "employee", "Copper & Electrical", "Sales Executive", "EmployeePass123!"),
        ]
        emp_map = {}
        for email, full_name, role, dept, title, pw in users:
            prof = Profile(
                id=uuid.uuid4(),
                company_id=company.id,
                email=email,
                full_name=full_name,
                role=role,
                is_active=True,
            )
            db.add(prof)
            db.flush()
            emp = Employee(
                company_id=company.id,
                profile_id=prof.id,
                full_name=full_name,
                email=email,
                role=role,
                department=dept,
                job_title=title,
                is_active=True,
                password_hash=hash_password(pw),
            )
            db.add(emp)
            db.flush()
            emp_map[role] = emp

        # Placeholder Mailbox (requires real IMAP/SMTP credentials to sync live)
        mailbox = EmailAccount(
            company_id=company.id,
            account_name="[SAMPLE] PTC Sales Inbox (Credentials Required)",
            provider="custom_imap",
            email_address="sales@ptctrade.example.com",
            sender_name="PTC Trade System",
            sender_email="sales@ptctrade.example.com",
            imap_host="imap.example.com",
            imap_port=993,
            imap_security="ssl_tls",
            imap_username="sales@ptctrade.example.com",
            smtp_host="smtp.example.com",
            smtp_port=465,
            smtp_security="ssl_tls",
            smtp_auth_method="password",
            smtp_username="sales@ptctrade.example.com",
            connection_status="pending",
            is_active=False,
            last_error="Configure real IMAP/SMTP credentials in Email Integration Settings.",
        )
        db.add(mailbox)
        db.flush()

        # Verified Product Catalog
        catalog_items = [
            ("CU-WIRE-2.5MM", "Electrolytic Bare Copper Wire 2.5mm", "Copper Wires", "99.97% pure Cu, Annealed, IEC 60228", "kg", Decimal("10.85"), 100),
            ("CU-CBL-4C-16", "Armoured 4-Core Copper Power Cable 16mm2", "Copper Cables", "XLPE Insulated, PVC Sheathed, 0.6/1kV", "meter", Decimal("14.20"), 500),
            ("NET-SW-24G-POE", "Managed 24-Port Gigabit PoE+ Industrial Switch", "Network Switches", "24x 1G PoE+, 4x 10G SFP+, 370W", "unit", Decimal("385.00"), 5),
            ("NET-CAT6A-305", "Cat6A Shielded Ethernet Cable S/FTP 305m", "Ethernet Cables", "23AWG Solid Copper, LSZH Jacket", "box", Decimal("195.00"), 10),
        ]
        for sku, name, cat, specs, unit, price, moq in catalog_items:
            db.add(
                ProductCatalogItem(
                    company_id=company.id,
                    sku=sku,
                    name=name,
                    category=cat,
                    specifications=specs,
                    unit=unit,
                    verified_unit_price=price,
                    currency="USD",
                    moq=moq,
                    in_stock=True,
                )
            )

        # Clearly marked [SAMPLE] customer emails
        now = datetime.now(timezone.utc)
        sample_emails = [
            (
                "karthick@apexindustrial.example",
                "Karthick",
                "Apex Industrial Corp",
                "[SAMPLE] Copper wire requirement - 2.5mm annealed",
                "Hi, need copper wires. Please share details for 2.5mm bare annealed copper wire.",
                "Copper Wires",
                "Product Enquiry",
                "High",
                "Copper Wire",
                None,
                ["2.5mm bare annealed"],
                None,
                now - timedelta(hours=5),
                False,
            ),
            (
                "procurement@gridnet-systems.example",
                "Elena Rostova",
                "GridNet Systems Ltd",
                "[SAMPLE] Urgent RFQ for 100 Network Switches",
                "Please provide a quotation for 100 network switches (24-port Gigabit PoE+ industrial managed) delivered to Rotterdam by next month.",
                "Network Switches",
                "Quotation Request",
                "Urgent",
                "24-Port Gigabit PoE+ Industrial Switch",
                "100 units",
                ["24-port Gigabit", "PoE+", "Industrial managed"],
                "Rotterdam, Netherlands",
                now - timedelta(hours=2),
                True,
            ),
            (
                "ops@metrobuild.example",
                "David Chen",
                "MetroBuild Electrical",
                "[SAMPLE] Damaged spool in shipment #MB-402",
                "We received shipment #MB-402 today and two spools of armoured copper cable had damaged outer jackets. Need urgent replacement.",
                "Copper Cables",
                "Complaint",
                "Urgent",
                "Armoured Copper Cable",
                "2 spools",
                ["Shipment #MB-402"],
                None,
                now - timedelta(hours=1),
                True,
            ),
        ]

        for idx, (c_email, c_name, c_comp, subj, body, prod_cat, purp, prio, p_name, qty, specs, loc, recv, hr) in enumerate(sample_emails):
            cust = Customer(
                company_id=company.id,
                email=c_email,
                full_name=c_name,
                company_name=c_comp,
                total_emails=1,
                first_contact_at=recv,
                last_contact_at=recv,
                assigned_employee_id=emp_map["employee"].id,
            )
            db.add(cust)
            db.flush()

            thread = EmailThread(
                company_id=company.id,
                email_account_id=mailbox.id,
                customer_id=cust.id,
                subject_normalized=subj,
                root_message_id=f"<sample-{idx}@ptctrade.example.com>",
                last_message_id=f"<sample-{idx}@ptctrade.example.com>",
                message_count=1,
                last_activity_at=recv,
            )
            db.add(thread)
            db.flush()

            em = Email(
                company_id=company.id,
                email_account_id=mailbox.id,
                thread_id=thread.id,
                customer_id=cust.id,
                assigned_employee_id=emp_map["employee"].id,
                message_id=f"<sample-{idx}@ptctrade.example.com>",
                direction="inbound",
                sender_name=c_name,
                sender_email=c_email,
                recipient_emails=["sales@ptctrade.example.com"],
                subject=subj,
                body_text=body,
                snippet=body[:180],
                received_at=recv,
                product_category=prod_cat,
                email_purpose=purp,
                purpose_labels=[purp],
                priority=prio,
                status="new",
                ai_status="completed",
                ack_status="sent",
                ack_sent_at=recv + timedelta(seconds=12),
                is_read=False,
                is_important=(prio == "Urgent"),
                requires_human_review=hr,
            )
            db.add(em)
            db.flush()

            db.add(
                EmailClassification(
                    company_id=company.id,
                    email_id=em.id,
                    model_used="sample-seed",
                    product_category=prod_cat,
                    email_category=purp,
                    purpose_labels=[purp],
                    intent=f"[SAMPLE] {purp} for {p_name}",
                    priority=prio,
                    customer_name=c_name,
                    company_name=c_comp,
                    product_name=p_name,
                    quantity=qty,
                    specifications=specs,
                    delivery_location=loc,
                    customer_requirements=body,
                    recommended_action="Review requirements and prepare commercial response.",
                    confidence=Decimal("0.950"),
                    requires_human_review=hr,
                    acknowledgement_required=True,
                )
            )
            db.add(
                EmailReply(
                    company_id=company.id,
                    email_id=em.id,
                    email_account_id=mailbox.id,
                    reply_type="acknowledgement",
                    status="sent",
                    recipient_email=c_email,
                    subject="We Have Received Your Enquiry – PTC Trade System",
                    body_text=(
                        f"Dear {c_name},\n\nThank you for contacting PTC Trade System.\n\n"
                        f"We have successfully received your enquiry regarding {p_name}.\n\n"
                        "Our team will review your message and get back to you shortly.\n\n"
                        "This is an automatic acknowledgement of receipt.\n\nBest regards,\nPTC Trade System"
                    ),
                    sent_at=recv + timedelta(seconds=12),
                )
            )

            if purp == "Quotation Request":
                db.add(
                    QuotationRequest(
                        company_id=company.id,
                        email_id=em.id,
                        customer_id=cust.id,
                        assigned_employee_id=emp_map["employee"].id,
                        reference_number=f"QR-SAMPLE-{idx+101}",
                        product_name=p_name,
                        product_category=prod_cat,
                        quantity=qty,
                        specifications=specs,
                        delivery_location=loc,
                        additional_requirements=body,
                        status="pending_review",
                    )
                )

        db.commit()
        print("Seeded sample dataset for PTC Trade System successfully.")
        print("Demo logins -> owner@ptctrade.example.com / OwnerPass123!, manager@ptctrade.example.com / ManagerPass123!, employee@ptctrade.example.com / EmployeePass123!")
    finally:
        db.close()


if __name__ == "__main__":
    seed_demo()
