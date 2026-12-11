"""
Automated Acceptance Tests (Section 26: TEST 1 through TEST 8)
Verifies the complete email lifecycle, AI classification, acknowledgement automation,
quotations, fault tolerance (OpenRouter/SMTP failures), idempotency, and multi-tenant isolation.
"""

import json
import uuid
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import List, Tuple

from app.automation.pipeline import email_pipeline
from app.core.security import encrypt_secret, hash_password
from app.integrations.ai.openrouter_client import OpenRouterCompletionResult
from app.integrations.email.base import ConnectionTestResult, EmailProviderAdapter, ParsedEmail, SMTPOutgoingMessage
from app.integrations.email.parser import parse_raw_email
from app.models import Company, Email, EmailAccount, EmailReply, Employee, Profile
from app.services.seed_company import seed_company_defaults


class FakeSMTPAdapter(EmailProviderAdapter):
    def __init__(self, should_fail: bool = False):
        self.should_fail = should_fail
        self.sent_messages: List[SMTPOutgoingMessage] = []

    def test_connection(self) -> ConnectionTestResult:
        return ConnectionTestResult(True, not self.should_fail, "IMAP OK", "SMTP OK" if not self.should_fail else "SMTP Fail")

    def fetch_new_messages(self, last_uid: int = 0, limit: int = 50) -> Tuple[List[ParsedEmail], int]:
        return [], last_uid

    def send_message(self, msg: SMTPOutgoingMessage) -> Tuple[str, str]:
        if self.should_fail:
            raise RuntimeError("554 SMTP connection refused by remote relay")
        self.sent_messages.append(msg)
        return f"<sent-{uuid.uuid4().hex[:10]}@ptctrade.example.com>", "250 2.0.0 OK"


class FakeOpenRouterClient:
    def __init__(self, mode: str = "copper"):
        self.mode = mode

    def chat_completion(self, db, company, messages, operation, **_kwargs) -> OpenRouterCompletionResult:
        if self.mode == "fail_api":
            raise RuntimeError("503 OpenRouter upstream unavailable")

        if self.mode == "invalid_json":
            return OpenRouterCompletionResult(
                content="NOT VALID JSON AT ALL",
                model="test-model",
                prompt_tokens=10,
                completion_tokens=10,
                total_tokens=20,
                latency_ms=50,
            )

        if operation in {"generate_reply", "regenerate_reply"}:
            return OpenRouterCompletionResult(
                content=json.dumps(
                    {
                        "subject": "Re: Customer Enquiry",
                        "body_text": "Dear Customer,\n\nThank you for your enquiry. Please find our draft response [INSERT VERIFIED PRICE].\n\nBest regards,\nPTC Trade System",
                        "missing_info_questions": ["Please confirm verified unit price before sending."],
                    }
                ),
                model="test-model",
                prompt_tokens=50,
                completion_tokens=40,
                total_tokens=90,
                latency_ms=100,
            )

        payloads = {
            "copper": {
                "product_category": "Copper Products",
                "email_category": "Product Enquiry",
                "purpose_labels": ["Product Enquiry"],
                "intent": "Customer wants copper wire details",
                "priority": "Normal",
                "customer_name": "Karthick",
                "company_name": None,
                "product_name": "Copper Wire",
                "quantity": None,
                "specifications": [],
                "delivery_location": None,
                "requested_delivery_date": None,
                "budget": None,
                "customer_requirements": "Customer is requesting copper wire details.",
                "recommended_action": "Sales team should share copper wire catalog.",
                "confidence": 0.96,
                "requires_human_review": False,
                "acknowledgement_required": True,
            },
            "quotation": {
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
            },
            "complaint": {
                "product_category": "Copper Cables",
                "email_category": "Complaint",
                "purpose_labels": ["Complaint"],
                "intent": "Damaged cable spool complaint",
                "priority": "Urgent",
                "customer_name": "David",
                "company_name": "MetroBuild",
                "product_name": "Copper Cables",
                "quantity": "2 spools",
                "specifications": [],
                "delivery_location": None,
                "requested_delivery_date": None,
                "budget": None,
                "customer_requirements": "Two spools arrived damaged.",
                "recommended_action": "Escalate immediately to quality and logistics.",
                "confidence": 0.94,
                "requires_human_review": True,
                "acknowledgement_required": True,
            },
        }
        return OpenRouterCompletionResult(
            content=json.dumps(payloads[self.mode]),
            model="test-model",
            prompt_tokens=100,
            completion_tokens=80,
            total_tokens=180,
            latency_ms=120,
        )


def _setup_company_and_mailbox(db, slug: str, owner_email: str):
    company = Company(
        name=f"Company {slug}",
        slug=slug,
        contact_email=f"sales@{slug}.example.com",
        ack_sender_display_name="PTC Trade System",
        openrouter_api_key_encrypted=encrypt_secret("sk-or-test-key"),
    )
    db.add(company)
    db.flush()
    seed_company_defaults(db, company)

    prof = Profile(id=uuid.uuid4(), company_id=company.id, email=owner_email, full_name="Owner User", role="owner")
    db.add(prof)
    db.flush()
    owner = Employee(
        company_id=company.id,
        profile_id=prof.id,
        full_name="Owner User",
        email=owner_email,
        role="owner",
        password_hash=hash_password("StrongPass123!"),
    )
    db.add(owner)
    db.flush()

    acc = EmailAccount(
        company_id=company.id,
        account_name="Primary Sales",
        provider="custom_imap",
        email_address=f"sales@{slug}.example.com",
        sender_name="PTC Trade System",
        sender_email=f"sales@{slug}.example.com",
        imap_host="imap.example.com",
        imap_port=993,
        imap_security="ssl_tls",
        imap_username=f"sales@{slug}.example.com",
        imap_password_encrypted=encrypt_secret("secret"),
        smtp_host="smtp.example.com",
        smtp_port=465,
        smtp_security="ssl_tls",
        smtp_auth_method="password",
        smtp_username=f"sales@{slug}.example.com",
        smtp_password_encrypted=encrypt_secret("secret"),
        connection_status="connected",
    )
    db.add(acc)
    db.commit()
    return company, owner, acc


def _make_raw_email(sender: str, subject: str, body: str, msg_id: str) -> bytes:
    m = EmailMessage()
    m["Message-ID"] = msg_id
    m["From"] = sender
    m["To"] = "sales@ptc.example.com"
    m["Subject"] = subject
    m.set_content(body)
    return m.as_bytes()


def test_acceptance_1_2_3_4_copper_quotation_complaint_and_dedup(db_session, monkeypatch):
    company, owner, acc = _setup_company_and_mailbox(db_session, "ptc", "owner@ptc.local")
    smtp = FakeSMTPAdapter(should_fail=False)

    # TEST 1: "Hi, need copper wires."
    from app.integrations.ai import classifier as clf_mod

    monkeypatch.setattr(clf_mod.email_classifier, "client", FakeOpenRouterClient("copper"))
    parsed1 = parse_raw_email(_make_raw_email("Karthick <karthick@buyer.com>", "Copper Wire", "Hi, need copper wires.", "<msg-1@buyer.com>"), imap_uid=1)
    email1, created1 = email_pipeline.process_incoming_email(db_session, company, acc, parsed1, smtp_adapter=smtp)

    assert created1 is True
    assert email1.product_category == "Copper Products"
    assert email1.email_purpose == "Product Enquiry"
    assert email1.ack_status == "sent"
    assert len(smtp.sent_messages) == 1
    assert "We Have Received Your Enquiry" in smtp.sent_messages[0].subject
    assert smtp.sent_messages[0].in_reply_to == "<msg-1@buyer.com>"

    # TEST 4: Duplicate processing of the exact same email
    email1_dup, created_dup = email_pipeline.process_incoming_email(db_session, company, acc, parsed1, smtp_adapter=smtp)
    assert created_dup is False
    assert email1_dup.id == email1.id
    assert len(smtp.sent_messages) == 1  # No duplicate acknowledgement!

    # TEST 2: "Please provide a quotation for 100 network switches."
    monkeypatch.setattr(clf_mod.email_classifier, "client", FakeOpenRouterClient("quotation"))
    parsed2 = parse_raw_email(_make_raw_email("Elena <elena@gridnet.com>", "RFQ Switches", "Please provide a quotation for 100 network switches.", "<msg-2@gridnet.com>"), imap_uid=2)
    email2, created2 = email_pipeline.process_incoming_email(db_session, company, acc, parsed2, smtp_adapter=smtp)

    assert created2 is True
    assert email2.product_category == "Networking Products"
    assert email2.email_purpose == "Quotation Request"
    assert email2.classification.quantity == "100"
    assert email2.ack_status == "sent"
    assert len(smtp.sent_messages) == 2

    # TEST 3: Complaint email
    monkeypatch.setattr(clf_mod.email_classifier, "client", FakeOpenRouterClient("complaint"))
    parsed3 = parse_raw_email(_make_raw_email("David <david@metro.com>", "Damaged Goods", "Two spools arrived damaged.", "<msg-3@metro.com>"), imap_uid=3)
    email3, _ = email_pipeline.process_incoming_email(db_session, company, acc, parsed3, smtp_adapter=smtp)

    assert email3.email_purpose == "Complaint"
    assert email3.priority == "Urgent"
    assert email3.requires_human_review is True
    assert email3.ack_status == "sent"


def test_acceptance_5_openrouter_failure_preserves_email(db_session, monkeypatch):
    company, _, acc = _setup_company_and_mailbox(db_session, "ptc5", "owner5@ptc.local")
    smtp = FakeSMTPAdapter(should_fail=False)

    from app.integrations.ai import classifier as clf_mod

    monkeypatch.setattr(clf_mod.email_classifier, "client", FakeOpenRouterClient("fail_api"))
    parsed = parse_raw_email(_make_raw_email("buyer@test.com", "Urgent Wire Order", "Need 500kg wire", "<msg-fail-ai@test.com>"), imap_uid=10)
    email, created = email_pipeline.process_incoming_email(db_session, company, acc, parsed, smtp_adapter=smtp)

    assert created is True
    assert email.id is not None  # Original email preserved!
    assert email.ai_status == "failed"
    assert email.requires_human_review is True
    assert email.classification is not None
    assert "503 OpenRouter" in (email.classification.error_message or "")

    # Retry succeeds once OpenRouter recovers
    monkeypatch.setattr(clf_mod.email_classifier, "client", FakeOpenRouterClient("copper"))
    clf = clf_mod.email_classifier.classify_email(db_session, company, email)
    db_session.commit()
    assert email.ai_status == "completed"
    assert clf.product_category == "Copper Products"


def test_acceptance_6_smtp_failure_not_marked_sent(db_session, monkeypatch):
    company, _, acc = _setup_company_and_mailbox(db_session, "ptc6", "owner6@ptc.local")
    failing_smtp = FakeSMTPAdapter(should_fail=True)

    from app.integrations.ai import classifier as clf_mod

    monkeypatch.setattr(clf_mod.email_classifier, "client", FakeOpenRouterClient("copper"))
    parsed = parse_raw_email(_make_raw_email("buyer@test.com", "Copper Inquiry", "Need copper wires", "<msg-fail-smtp@test.com>"), imap_uid=11)
    email, _ = email_pipeline.process_incoming_email(db_session, company, acc, parsed, smtp_adapter=failing_smtp)

    assert email.ack_status == "failed"
    assert email.ack_sent_at is None
    assert "554 SMTP" in (email.ack_error or "")
    ack_reply = db_session.query(EmailReply).filter(EmailReply.email_id == email.id, EmailReply.reply_type == "acknowledgement").first()
    assert ack_reply is not None
    assert ack_reply.status == "failed"


def test_acceptance_7_and_8_reply_workflow_and_tenant_isolation(client, db_session, monkeypatch):
    # Setup Company A and Company B
    comp_a, owner_a, acc_a = _setup_company_and_mailbox(db_session, "compa", "owner@compa.example.com")
    comp_b, owner_b, acc_b = _setup_company_and_mailbox(db_session, "compb", "owner@compb.example.com")

    from app.integrations.ai import classifier as clf_mod, reply_assistant as reply_mod
    from app.api import replies as replies_api

    monkeypatch.setattr(clf_mod.email_classifier, "client", FakeOpenRouterClient("quotation"))
    monkeypatch.setattr(reply_mod.reply_assistant, "client", FakeOpenRouterClient("quotation"))
    fake_smtp = FakeSMTPAdapter(should_fail=False)
    monkeypatch.setattr(replies_api, "build_adapter_for_account", lambda _acc: fake_smtp)

    parsed = parse_raw_email(_make_raw_email("buyer@client.com", "Quote 100 switches", "Please quote 100 switches", "<msg-t7@client.com>"), imap_uid=1)
    email_a, _ = email_pipeline.process_incoming_email(db_session, comp_a, acc_a, parsed, smtp_adapter=fake_smtp)

    # Login as Company A owner
    login_a = client.post("/api/auth/login", json={"email": "owner@compa.example.com", "password": "StrongPass123!"})
    assert login_a.status_code == 200
    token_a = login_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # TEST 7: Generate AI reply -> Edit draft -> Explicitly approve & send in thread
    gen_res = client.post(f"/api/ai/generate-reply/{email_a.id}", json={"tone": "professional"}, headers=headers_a)
    assert gen_res.status_code == 200
    reply_id = gen_res.json()["reply_id"]

    draft_res = client.post(
        "/api/replies/draft",
        json={"email_id": str(email_a.id), "reply_id": reply_id, "subject": "Re: Quote 100 switches", "body_text": "Verified Quote: $385/unit"},
        headers=headers_a,
    )
    assert draft_res.status_code == 200

    # Reject send without explicit approval
    no_approve = client.post(
        "/api/replies/send",
        json={"email_id": str(email_a.id), "reply_id": reply_id, "subject": "Re: Quote 100 switches", "body_text": "Verified Quote: $385/unit", "explicit_approval": False},
        headers=headers_a,
    )
    assert no_approve.status_code == 400

    # Approve and send
    send_res = client.post(
        "/api/replies/send",
        json={"email_id": str(email_a.id), "reply_id": reply_id, "subject": "Re: Quote 100 switches", "body_text": "Verified Quote: $385/unit", "explicit_approval": True},
        headers=headers_a,
    )
    assert send_res.status_code == 200
    assert send_res.json()["status"] == "sent"
    assert fake_smtp.sent_messages[-1].in_reply_to == "<msg-t7@client.com>"

    # TEST 8: Employee/Owner from Company B cannot access Company A's email or quotations
    login_b = client.post("/api/auth/login", json={"email": "owner@compb.example.com", "password": "StrongPass123!"})
    assert login_b.status_code == 200
    headers_b = {"Authorization": f"Bearer {login_b.json()['access_token']}"}

    cross_detail = client.get(f"/api/emails/{email_a.id}", headers=headers_b)
    assert cross_detail.status_code == 404

    cross_list = client.get("/api/emails", headers=headers_b)
    assert cross_list.status_code == 200
    assert cross_list.json()["total"] == 0
