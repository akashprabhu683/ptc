"""Integration tests for Quotation Request workflow, Analytics endpoints, and Health check."""

import json
import uuid
from email.message import EmailMessage
from typing import List, Tuple

from app.automation.pipeline import email_pipeline
from app.core.security import encrypt_secret, hash_password
from app.integrations.ai.openrouter_client import OpenRouterCompletionResult
from app.integrations.email.base import ConnectionTestResult, EmailProviderAdapter, ParsedEmail, SMTPOutgoingMessage
from app.integrations.email.parser import parse_raw_email
from app.models import Company, EmailAccount, Employee, Profile
from app.services.seed_company import seed_company_defaults


class _FakeSMTP(EmailProviderAdapter):
    def __init__(self):
        self.sent: List[SMTPOutgoingMessage] = []

    def test_connection(self) -> ConnectionTestResult:
        return ConnectionTestResult(True, True, "OK", "OK")

    def fetch_new_messages(self, last_uid: int = 0, limit: int = 50) -> Tuple[List[ParsedEmail], int]:
        return [], last_uid

    def send_message(self, msg: SMTPOutgoingMessage) -> Tuple[str, str]:
        self.sent.append(msg)
        return f"<q-{uuid.uuid4().hex[:8]}@ptcq.example.com>", "250 OK"


class _FakeQuoteAI:
    def chat_completion(self, db, company, messages, operation, **_kwargs) -> OpenRouterCompletionResult:
        return OpenRouterCompletionResult(
            content=json.dumps(
                {
                    "product_category": "Networking Products",
                    "email_category": "Quotation Request",
                    "purpose_labels": ["Quotation Request"],
                    "intent": "Customer requests quotation for 100 network switches",
                    "priority": "High",
                    "customer_name": "Elena",
                    "company_name": "GridNet",
                    "product_name": "Network Switches",
                    "quantity": "100",
                    "specifications": ["Managed Gigabit"],
                    "delivery_location": "Rotterdam",
                    "requested_delivery_date": None,
                    "budget": None,
                    "customer_requirements": "Quotation for 100 network switches.",
                    "recommended_action": "Prepare verified quotation and send.",
                    "confidence": 0.97,
                    "requires_human_review": True,
                    "acknowledgement_required": True,
                }
            ),
            model="test-model",
            prompt_tokens=80,
            completion_tokens=60,
            total_tokens=140,
            latency_ms=90,
        )


def test_quotation_workflow_and_analytics_endpoints(client, db_session, monkeypatch):
    company = Company(
        name="PTC Quotes Co",
        slug="ptcq",
        contact_email="sales@ptcq.example.com",
        ack_sender_display_name="PTC Trade System",
        openrouter_api_key_encrypted=encrypt_secret("sk-or-test"),
    )
    db_session.add(company)
    db_session.flush()
    seed_company_defaults(db_session, company)

    prof = Profile(id=uuid.uuid4(), company_id=company.id, email="owner@ptcq.example.com", full_name="Owner", role="owner")
    db_session.add(prof)
    db_session.flush()
    db_session.add(
        Employee(
            company_id=company.id,
            profile_id=prof.id,
            full_name="Owner",
            email="owner@ptcq.example.com",
            role="owner",
            password_hash=hash_password("StrongPass123!"),
        )
    )
    acc = EmailAccount(
        company_id=company.id,
        account_name="Sales",
        provider="custom_imap",
        email_address="sales@ptcq.example.com",
        sender_name="PTC Trade System",
        sender_email="sales@ptcq.example.com",
        imap_host="imap.example.com",
        imap_port=993,
        imap_security="ssl_tls",
        imap_username="sales@ptcq.example.com",
        imap_password_encrypted=encrypt_secret("pw"),
        smtp_host="smtp.example.com",
        smtp_port=465,
        smtp_security="ssl_tls",
        smtp_auth_method="password",
        smtp_username="sales@ptcq.example.com",
        smtp_password_encrypted=encrypt_secret("pw"),
        connection_status="connected",
    )
    db_session.add(acc)
    db_session.commit()

    from app.integrations.ai import classifier as clf_mod
    from app.api import quotations as quotes_api

    monkeypatch.setattr(clf_mod.email_classifier, "client", _FakeQuoteAI())
    fake_smtp = _FakeSMTP()
    monkeypatch.setattr(quotes_api, "build_adapter_for_account", lambda _acc: fake_smtp)

    m = EmailMessage()
    m["Message-ID"] = "<rfq-100@buyer.example.com>"
    m["From"] = "Elena <elena@gridnet.example.com>"
    m["To"] = acc.email_address
    m["Subject"] = "RFQ for 100 network switches"
    m.set_content("Please provide a quotation for 100 network switches delivered to Rotterdam.")

    parsed = parse_raw_email(m.as_bytes(), imap_uid=5)
    email, created = email_pipeline.process_incoming_email(db_session, company, acc, parsed, smtp_adapter=fake_smtp)
    assert created is True
    assert email.email_purpose == "Quotation Request"

    login = client.post("/api/auth/login", json={"email": "owner@ptcq.example.com", "password": "StrongPass123!"})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    q_list = client.get("/api/quotations", headers=headers)
    assert q_list.status_code == 200
    assert len(q_list.json()) == 1
    q_id = q_list.json()[0]["id"]
    assert q_list.json()[0]["quantity"] == "100"

    no_price = client.post(f"/api/quotations/{q_id}/generate-draft", headers=headers)
    assert no_price.status_code == 400

    patch_res = client.patch(
        f"/api/quotations/{q_id}",
        json={
            "unit_price": "385.00",
            "total_price": "38500.00",
            "currency": "USD",
            "lead_time": "14 business days",
            "commercial_terms": "50% advance, 50% before shipment",
        },
        headers=headers,
    )
    assert patch_res.status_code == 200

    draft_res = client.post(f"/api/quotations/{q_id}/generate-draft", headers=headers)
    assert draft_res.status_code == 200
    assert "38,500.00" in draft_res.json()["quotation_draft"]

    send_res = client.post(f"/api/quotations/{q_id}/send", headers=headers)
    assert send_res.status_code == 200
    assert send_res.json()["status"] == "sent"

    overview = client.get("/api/analytics/overview", headers=headers)
    assert overview.status_code == 200
    ov_data = overview.json()
    assert ov_data["total_emails"] == 1
    assert ov_data["ai_classified_emails"] == 1
    assert ov_data["acknowledgements_sent"] == 1

    demand = client.get("/api/analytics/product-demand", headers=headers)
    assert demand.status_code == 200
    assert demand.json()[0]["category"] == "Networking Products"

    health = client.get("/api/health/system", headers=headers)
    assert health.status_code == 200
    assert health.json()["database_status"] == "healthy"

    # Catalog & Availability CRUD + Catalog-grounded Reply Recommendation
    cat_create = client.post(
        "/api/settings/catalog",
        json={
            "sku": "NET-SW-24G",
            "name": "Managed 24-Port Gigabit Network Switch",
            "category": "Networking Products",
            "specifications": "24x 1G PoE+, 4x 10G SFP+",
            "unit": "unit",
            "verified_unit_price": 385.0,
            "currency": "USD",
            "moq": 5,
            "availability_status": "in_stock",
            "stock_quantity": 240,
            "lead_time": "Ships within 24 hours",
        },
        headers=headers,
    )
    assert cat_create.status_code == 201
    item_id = cat_create.json()["id"]
    assert cat_create.json()["availability_status"] == "in_stock"
    assert cat_create.json()["stock_quantity"] == 240

    rec_res = client.get(f"/api/ai/recommend-reply/{email.id}", headers=headers)
    assert rec_res.status_code == 200
    rec_data = rec_res.json()
    assert len(rec_data["matched_products"]) == 1
    assert rec_data["matched_products"][0]["sku"] == "NET-SW-24G"
    assert "In Stock" in rec_data["body_text"]
    assert "385.00" in rec_data["body_text"]

    # Toggle availability to out_of_stock and verify recommendation reflects it
    upd = client.patch(
        f"/api/settings/catalog/{item_id}",
        json={"availability_status": "out_of_stock", "stock_quantity": 0, "lead_time": "14 business days"},
        headers=headers,
    )
    assert upd.status_code == 200
    assert upd.json()["in_stock"] is False

    rec_out = client.get(f"/api/ai/recommend-reply/{email.id}", headers=headers)
    assert rec_out.status_code == 200
    assert "Out of Stock" in rec_out.json()["body_text"]
    assert "14 business days" in rec_out.json()["body_text"]
