"""承包商合规模式测试：状态计算、字段提取、API、提醒调度。"""
from __future__ import annotations

import io
import json
import uuid
from datetime import date

import fitz
import pytest

from app.db import Certificate, ReminderLog, Subcontractor
from app.db.session import SessionLocal
from app.services.compliance import reminders as reminders_mod
from app.services.compliance.extractor import heuristic_extract, parse_date
from app.services.compliance.status import certificate_status, due_threshold
from tests.helpers import auth_headers, current_user_id


def make_coi_pdf(exp1: str = "01/15/2027", exp2: str = "03/01/2027") -> bytes:
    """合成一份 ACORD 25 风格的保险证明（两张保单，最早到期的是第一张）。"""
    doc = fitz.open()
    page = doc.new_page()
    lines = [
        "CERTIFICATE OF LIABILITY INSURANCE",
        "INSURER A: Acme Mutual Insurance Co",
        "POLICY NUMBER: GL-4455667",
        "GENERAL LIABILITY EACH OCCURRENCE $1,000,000",
        f"POLICY EFF 01/15/2026    POLICY EXP {exp1}",
        "INSURER B: Beacon Casualty",
        "POLICY NUMBER: WC-9988776",
        f"POLICY EFF 03/01/2026    POLICY EXP {exp2}",
    ]
    for i, line in enumerate(lines):
        page.insert_text((72, 80 + i * 24), line, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


# ---------- 纯函数 ----------
def test_parse_date_formats():
    assert parse_date("2027-01-15") == date(2027, 1, 15)
    assert parse_date("01/15/2027") == date(2027, 1, 15)
    assert parse_date("1-5-27") == date(2027, 1, 5)
    assert parse_date("13/45/2027") is None
    assert parse_date("") is None


def test_certificate_status_boundaries():
    today = date(2026, 6, 1)
    assert certificate_status(date(2026, 5, 31), True, today) == "expired"
    assert certificate_status(date(2026, 6, 1), True, today) == "expiring"  # 当天到期仍算 expiring
    assert certificate_status(date(2026, 7, 1), True, today) == "expiring"  # 正好 30 天
    assert certificate_status(date(2026, 7, 2), True, today) == "valid"
    assert certificate_status(date(2030, 1, 1), False, today) == "needs_review"  # 未确认不算有效
    assert certificate_status(None, True, today) == "needs_review"


def test_due_threshold():
    today = date(2026, 6, 1)
    assert due_threshold(date(2026, 8, 1), today) is None
    assert due_threshold(date(2026, 7, 1), today) == 30
    assert due_threshold(date(2026, 6, 15), today) == 14
    assert due_threshold(date(2026, 6, 8), today) == 7
    assert due_threshold(date(2026, 6, 1), today) == 7
    assert due_threshold(date(2026, 5, 20), today) == 0


def test_heuristic_picks_earliest_expiry_not_effective_date():
    text = (
        "INSURER A: Acme Mutual\nPOLICY NUMBER: GL-4455667\n"
        "POLICY EFF 01/15/2026 POLICY EXP 06/30/2027\n"
        "POLICY EFF 03/01/2026 POLICY EXP 03/01/2027\n"
    )
    r = heuristic_extract(text)
    assert r["expiry_date"] == date(2027, 3, 1)
    assert r["effective_date"] == date(2026, 1, 15)
    assert r["policy_number"] == "GL-4455667"
    assert r["insurer"].startswith("Acme Mutual")
    assert date(2027, 6, 30) in r["candidate_dates"]


def test_heuristic_no_labels_leaves_expiry_empty():
    r = heuristic_extract("Some letter dated 02/02/2026 with no labels")
    assert r["expiry_date"] is None
    assert date(2026, 2, 2) in r["candidate_dates"]


# ---------- API ----------
def _create_sub(client, name="Sparky Electric", email="sparky@example.com") -> dict:
    r = client.post("/api/compliance/subcontractors", json={"name": name, "contact_email": email, "trade": "electrical"})
    assert r.status_code == 201, r.text
    return r.json()


def _upload(client, sub_id: int, data: bytes | None = None, name: str = "coi.pdf"):
    return client.post(
        "/api/compliance/certificates",
        data={"subcontractor_id": str(sub_id)},
        files={"file": (name, io.BytesIO(data or make_coi_pdf()), "application/pdf")},
    )


def test_upload_extracts_and_requires_confirmation(client):
    sub = _create_sub(client)
    r = _upload(client, sub["id"])
    assert r.status_code == 201, r.text
    cid = r.json()["id"]

    got = client.get("/api/compliance/certificates", params={"subcontractor_id": sub["id"]}).json()
    assert len(got) == 1
    c = got[0]
    assert c["id"] == cid
    assert c["extract_status"] == "extracted"
    assert c["extract_method"] == "heuristic"
    assert c["expiry_date"] == "2027-01-15"  # 两张保单取最早到期
    assert c["policy_number"] == "GL-4455667"
    assert c["confirmed"] is False
    assert c["status"] == "needs_review"  # 提取结果未确认 → 不算有效

    r = client.patch(f"/api/compliance/certificates/{cid}", json={"confirmed": True})
    assert r.status_code == 200
    assert r.json()["status"] in ("valid", "expiring", "expired")
    assert r.json()["confirmed"] is True


def test_changing_dates_resets_confirmation(client):
    sub = _create_sub(client)
    cid = _upload(client, sub["id"]).json()["id"]
    client.patch(f"/api/compliance/certificates/{cid}", json={"confirmed": True})
    r = client.patch(f"/api/compliance/certificates/{cid}", json={"expiry_date": "2028-02-02"})
    assert r.json()["expiry_date"] == "2028-02-02"
    assert r.json()["confirmed"] is False
    # 同一请求里一并确认则保持确认
    r = client.patch(f"/api/compliance/certificates/{cid}", json={"expiry_date": "2028-03-03", "confirmed": True})
    assert r.json()["confirmed"] is True


def test_cannot_confirm_without_expiry(client):
    sub = _create_sub(client)
    cid = _upload(client, sub["id"]).json()["id"]
    client.patch(f"/api/compliance/certificates/{cid}", json={"expiry_date": None})
    r = client.patch(f"/api/compliance/certificates/{cid}", json={"confirmed": True})
    assert r.status_code == 422


def test_upload_rejects_non_pdf_and_foreign_sub(client):
    sub = _create_sub(client)
    r = client.post(
        "/api/compliance/certificates",
        data={"subcontractor_id": str(sub["id"])},
        files={"file": ("evil.exe", io.BytesIO(b"x"), "application/octet-stream")},
    )
    assert r.status_code == 400
    assert _upload(client, 99999999).status_code == 404


def test_scanned_or_empty_pdf_marks_error(client):
    doc = fitz.open()
    doc.new_page()  # 无文本层
    empty = doc.tobytes()
    doc.close()
    sub = _create_sub(client)
    r = _upload(client, sub["id"], data=empty)
    assert r.status_code == 201
    got = client.get("/api/compliance/certificates").json()
    assert got[0]["extract_status"] == "error"


def test_user_isolation(client):
    from fastapi.testclient import TestClient

    from app.main import app

    sub = _create_sub(client)
    cid = _upload(client, sub["id"]).json()["id"]
    with TestClient(app) as other:
        other.headers = auth_headers(other)
        assert other.get("/api/compliance/subcontractors").json() == []
        assert other.get("/api/compliance/certificates").json() == []
        assert other.patch(f"/api/compliance/certificates/{cid}", json={"confirmed": True}).status_code == 404
        assert other.delete(f"/api/compliance/certificates/{cid}").status_code == 404
        assert other.delete(f"/api/compliance/subcontractors/{sub['id']}").status_code == 404
        assert _upload(other, sub["id"]).status_code == 404


def test_delete_subcontractor_cascades(client):
    sub = _create_sub(client)
    cid = _upload(client, sub["id"]).json()["id"]
    db = SessionLocal()
    try:
        path = db.get(Certificate, cid).file_path
    finally:
        db.close()
    import os

    assert os.path.exists(path)
    assert client.delete(f"/api/compliance/subcontractors/{sub['id']}").status_code == 204
    assert not os.path.exists(path)
    assert client.get("/api/compliance/certificates").json() == []


def test_dashboard_counts_and_attention_order(client):
    s1 = _create_sub(client, "A Plumbing")
    s2 = _create_sub(client, "B Roofing", email="")
    ids = []
    for sub, exp in ((s1, "2020-01-01"), (s1, "2099-01-01"), (s2, "2020-06-01")):
        cid = _upload(client, sub["id"]).json()["id"]
        client.patch(f"/api/compliance/certificates/{cid}", json={"expiry_date": exp, "confirmed": True})
        ids.append(cid)
    _upload(client, s2["id"])  # 一份未确认
    d = client.get("/api/compliance/dashboard").json()
    assert d["expired"] == 2 and d["valid"] == 1 and d["needs_review"] == 1
    assert d["subcontractors"] == 2
    assert [a["expiry_date"] for a in d["attention"]] == ["2020-01-01", "2020-06-01"]
    subs = {s["name"]: s for s in client.get("/api/compliance/subcontractors").json()}
    assert subs["A Plumbing"]["worst_status"] == "expired"
    assert subs["B Roofing"]["certificate_count"] == 2


def test_llm_extraction_path_with_mock(client, monkeypatch):
    from app.core.config import get_settings
    from app.services.generation import llm

    payload = {
        "insurer": "Mock Insurer", "policy_number": "MOCK-123456", "coverage_type": "General Liability",
        "coverage_amount": "$2,000,000", "effective_date": "2026-02-01", "expiry_date": "2027-02-01",
        "all_expiry_dates": ["2027-02-01", "2027-09-09"],
    }
    monkeypatch.setattr(llm, "chat_completion", lambda *a, **k: "Sure!\n" + json.dumps(payload))
    get_settings().deepseek_api_key = "sk-test"  # conftest 会在用例后复位
    sub = _create_sub(client)
    _upload(client, sub["id"])
    c = client.get("/api/compliance/certificates").json()[0]
    assert c["extract_method"] == "llm"
    assert c["insurer"] == "Mock Insurer"
    assert c["expiry_date"] == "2027-02-01"
    assert "2027-09-09" in c["candidate_dates"]


def test_llm_garbage_falls_back_to_heuristic(client, monkeypatch):
    from app.core.config import get_settings
    from app.services.generation import llm

    monkeypatch.setattr(llm, "chat_completion", lambda *a, **k: "I cannot help with that")
    get_settings().deepseek_api_key = "sk-test"
    sub = _create_sub(client)
    _upload(client, sub["id"])
    c = client.get("/api/compliance/certificates").json()[0]
    assert c["extract_method"] == "heuristic"
    assert c["expiry_date"] == "2027-01-15"


# ---------- 提醒 ----------
@pytest.fixture
def sent(monkeypatch):
    box: list[tuple[str, str]] = []

    def fake_send(to, subject, text, html):
        box.append((to, subject))
        return True

    monkeypatch.setattr(reminders_mod, "_send", fake_send)
    return box


def _seed(client, email="sub@example.com", expiry=date(2026, 6, 20), confirmed=True) -> tuple[int, int]:
    db = SessionLocal()
    try:
        uid = current_user_id()
        sub = Subcontractor(user_id=uid, name=f"S-{uuid.uuid4().hex[:4]}", contact_email=email)
        db.add(sub)
        db.commit()
        cert = Certificate(
            user_id=uid, subcontractor_id=sub.id, filename="x.pdf", file_path="x.pdf",
            extract_status="extracted", expiry_date=expiry, confirmed=confirmed,
        )
        db.add(cert)
        db.commit()
        return uid, cert.id
    finally:
        db.close()


def _run(uid, today):
    db = SessionLocal()
    try:
        return reminders_mod.run_reminders(db, today=today, user_id=uid)
    finally:
        db.close()


def test_reminder_sent_once_per_threshold(client, sent):
    uid, _ = _seed(client, expiry=date(2026, 6, 20))
    r = _run(uid, date(2026, 6, 1))  # 19 天 → 30 天档
    assert r["sent"] == 1
    assert [s for _, s in sent][0].startswith("Reminder:")
    assert len(sent) == 2  # 分包商 + 总包商抄送
    assert _run(uid, date(2026, 6, 2))["sent"] == 0  # 同档不重发
    assert _run(uid, date(2026, 6, 8))["sent"] == 1  # 12 天 → 14 天档
    assert _run(uid, date(2026, 6, 14))["sent"] == 1  # 6 天 → 7 天档
    assert _run(uid, date(2026, 6, 21))["sent"] == 1  # 已过期档
    assert "has expired" in sent[-2][1]
    assert _run(uid, date(2026, 6, 30))["sent"] == 0  # 过期档也只发一次


def test_unconfirmed_and_no_email_are_not_sent(client, sent):
    uid, _ = _seed(client, confirmed=False)
    assert _run(uid, date(2026, 6, 19))["sent"] == 0
    uid, _ = _seed(client, email="", confirmed=True)
    r = _run(uid, date(2026, 6, 19))
    assert r["sent"] == 0 and r["skipped_no_email"] == 1
    assert sent == []


def test_failed_send_not_logged_and_retried(client, monkeypatch):
    uid, cid = _seed(client)
    monkeypatch.setattr(reminders_mod, "_send", lambda *a: False)
    r = _run(uid, date(2026, 6, 19))
    assert r["failed"] == 1 and r["sent"] == 0
    db = SessionLocal()
    try:
        assert db.query(ReminderLog).filter(ReminderLog.certificate_id == cid).count() == 0
    finally:
        db.close()
    monkeypatch.setattr(reminders_mod, "_send", lambda *a: True)
    assert _run(uid, date(2026, 6, 19))["sent"] == 1


def test_renewal_restarts_reminder_cycle(client, sent):
    uid, cid = _seed(client, expiry=date(2026, 6, 20))
    assert _run(uid, date(2026, 6, 19))["sent"] == 1
    db = SessionLocal()
    try:
        db.get(Certificate, cid).expiry_date = date(2027, 6, 20)  # 续期
        db.commit()
    finally:
        db.close()
    assert _run(uid, date(2026, 6, 20))["sent"] == 0  # 离新到期日还远
    assert _run(uid, date(2027, 6, 1))["sent"] == 1  # 新周期的 30 天档


def test_manual_run_endpoint(client, sent):
    _seed(client, expiry=date(2020, 1, 1))  # 早已过期
    r = client.post("/api/compliance/reminders/run")
    assert r.status_code == 200
    assert r.json()["sent"] == 1
    assert client.post("/api/compliance/reminders/run").json()["sent"] == 0
