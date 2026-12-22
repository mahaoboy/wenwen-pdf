"""承包商合规模式：分包商、保险证明上传提取与确认、仪表盘、手动触发提醒。"""
from __future__ import annotations

import json
import logging
import shutil
import uuid
from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.documents import ALLOWED_SUFFIX, UPLOAD_DIR, _is_within_uploads, _safe_upload_name
from app.core.config import get_settings
from app.db import Certificate, ReminderLog, Subcontractor, User
from app.db.session import SessionLocal, get_db
from app.schemas import (
    CertificateOut,
    CertificatePatch,
    DashboardOut,
    SubcontractorIn,
    SubcontractorOut,
    SubcontractorPatch,
)
from app.services.compliance.reminders import run_reminders
from app.services.compliance.status import certificate_status, days_until
from app.services.metrics import client_ip, record

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/compliance", tags=["compliance"])

COMPLIANCE_DIR = UPLOAD_DIR / "compliance"
_SEVERITY = {"expired": 3, "expiring": 2, "needs_review": 1, "valid": 0}


def _cert_out(c: Certificate, sub_name: str, today: date) -> CertificateOut:
    try:
        cands = [date.fromisoformat(x) for x in json.loads(c.candidate_dates or "[]")]
    except ValueError:
        cands = []
    return CertificateOut(
        id=c.id,
        subcontractor_id=c.subcontractor_id,
        subcontractor_name=sub_name,
        filename=c.filename,
        extract_status=c.extract_status,
        extract_method=c.extract_method,
        insurer=c.insurer,
        policy_number=c.policy_number,
        coverage_type=c.coverage_type,
        coverage_amount=c.coverage_amount,
        effective_date=c.effective_date,
        expiry_date=c.expiry_date,
        candidate_dates=cands,
        confirmed=c.confirmed,
        status=certificate_status(c.expiry_date, c.confirmed, today),
        days_left=days_until(c.expiry_date, today),
    )


def _own_sub(db: Session, user: User, sub_id: int) -> Subcontractor:
    sub = db.query(Subcontractor).filter(Subcontractor.id == sub_id, Subcontractor.user_id == user.id).first()
    if sub is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Subcontractor not found")
    return sub


def _own_cert(db: Session, user: User, cert_id: int) -> Certificate:
    cert = db.query(Certificate).filter(Certificate.id == cert_id, Certificate.user_id == user.id).first()
    if cert is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Certificate not found")
    return cert


def _sub_out(db: Session, sub: Subcontractor, today: date) -> SubcontractorOut:
    certs = db.query(Certificate).filter(Certificate.subcontractor_id == sub.id).all()
    worst = "no_certificate"
    if certs:
        statuses = [certificate_status(c.expiry_date, c.confirmed, today) for c in certs]
        worst = max(statuses, key=lambda x: _SEVERITY[x])
    return SubcontractorOut(
        id=sub.id,
        name=sub.name,
        contact_email=sub.contact_email,
        trade=sub.trade,
        worst_status=worst,
        certificate_count=len(certs),
    )


# ---------------- 分包商 ----------------
@router.post("/subcontractors", response_model=SubcontractorOut, status_code=status.HTTP_201_CREATED)
def create_subcontractor(
    body: SubcontractorIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> SubcontractorOut:
    name = body.name.strip()
    if not name:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Name is required")
    sub = Subcontractor(user_id=user.id, name=name[:255], contact_email=body.contact_email or "", trade=body.trade[:64])
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return _sub_out(db, sub, date.today())


@router.get("/subcontractors", response_model=list[SubcontractorOut])
def list_subcontractors(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[SubcontractorOut]:
    today = date.today()
    subs = db.query(Subcontractor).filter(Subcontractor.user_id == user.id).order_by(Subcontractor.name).all()
    return [_sub_out(db, s, today) for s in subs]


@router.patch("/subcontractors/{sub_id}", response_model=SubcontractorOut)
def update_subcontractor(
    sub_id: int, body: SubcontractorPatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> SubcontractorOut:
    sub = _own_sub(db, user, sub_id)
    if body.name is not None:
        if not body.name.strip():
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Name is required")
        sub.name = body.name.strip()[:255]
    if "contact_email" in body.model_fields_set:
        sub.contact_email = body.contact_email or ""
    if body.trade is not None:
        sub.trade = body.trade[:64]
    db.commit()
    return _sub_out(db, sub, date.today())


def _delete_cert_files_and_rows(db: Session, certs: list[Certificate]) -> None:
    for c in certs:
        from pathlib import Path

        stored = Path(c.file_path)
        if _is_within_uploads(stored):
            stored.unlink(missing_ok=True)
        db.query(ReminderLog).filter(ReminderLog.certificate_id == c.id).delete()
        db.delete(c)


@router.delete("/subcontractors/{sub_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subcontractor(sub_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    sub = _own_sub(db, user, sub_id)
    certs = db.query(Certificate).filter(Certificate.subcontractor_id == sub.id).all()
    _delete_cert_files_and_rows(db, certs)
    db.delete(sub)
    db.commit()


# ---------------- 证件 ----------------
@router.post("/certificates", response_model=CertificateOut, status_code=status.HTTP_201_CREATED)
def upload_certificate(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile,
    subcontractor_id: int = Form(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CertificateOut:
    sub = _own_sub(db, user, subcontractor_id)
    if not (file.filename or "").lower().endswith(ALLOWED_SUFFIX):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only PDF files are supported")
    max_mb = get_settings().max_upload_mb
    if file.size and file.size > max_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"File too large (max {max_mb}MB)")

    COMPLIANCE_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = _safe_upload_name(file.filename)
    dest = COMPLIANCE_DIR / f"c{user.id}_{uuid.uuid4().hex[:8]}_{safe_name}"
    if not _is_within_uploads(dest):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid file name")
    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    cert = Certificate(
        user_id=user.id, subcontractor_id=sub.id, filename=safe_name, file_path=str(dest), extract_status="extracting"
    )
    db.add(cert)
    db.commit()
    db.refresh(cert)
    background_tasks.add_task(_extract_certificate, cert.id)
    record("cert_upload", ip=client_ip(request), user_id=user.id, meta={"size": file.size or 0})
    return _cert_out(cert, sub.name, date.today())


def _extract_certificate(cert_id: int) -> None:
    """后台：PDF 文本 → 字段提取 → 落库（等待用户确认）。"""
    db = SessionLocal()
    try:
        cert = db.get(Certificate, cert_id)
        if cert is None:
            return
        try:
            from app.services.compliance.extractor import extract_certificate_fields
            from app.services.parsing.extractor import extract_pages

            pages = extract_pages(cert.file_path)
            text = "\n\n".join(p["text"] for p in pages)
            if not text.strip():
                raise ValueError("no text found in PDF")
            owner = db.get(User, cert.user_id)
            fields, method = extract_certificate_fields(text, api_key=(owner.deepseek_api_key or None) if owner else None)
            cert.insurer = fields.get("insurer", "")[:255]
            cert.policy_number = fields.get("policy_number", "")[:128]
            cert.coverage_type = fields.get("coverage_type", "")[:128]
            cert.coverage_amount = fields.get("coverage_amount", "")[:64]
            cert.effective_date = fields.get("effective_date")
            cert.expiry_date = fields.get("expiry_date")
            cert.candidate_dates = json.dumps([d.isoformat() for d in fields.get("candidate_dates", [])])
            cert.extract_method = method
            cert.extract_status = "extracted"
        except Exception:
            logger.exception("证件提取失败 cert_id=%s", cert_id)
            db.rollback()
            cert = db.get(Certificate, cert_id)
            cert.extract_status = "error"
        db.commit()
    finally:
        db.close()


@router.get("/certificates", response_model=list[CertificateOut])
def list_certificates(
    subcontractor_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[CertificateOut]:
    today = date.today()
    q = db.query(Certificate).filter(Certificate.user_id == user.id)
    if subcontractor_id is not None:
        q = q.filter(Certificate.subcontractor_id == subcontractor_id)
    names = {s.id: s.name for s in db.query(Subcontractor).filter(Subcontractor.user_id == user.id)}
    return [_cert_out(c, names.get(c.subcontractor_id, ""), today) for c in q.order_by(Certificate.expiry_date.is_(None), Certificate.expiry_date).all()]


@router.patch("/certificates/{cert_id}", response_model=CertificateOut)
def update_certificate(
    cert_id: int, body: CertificatePatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> CertificateOut:
    cert = _own_cert(db, user, cert_id)
    for field in ("insurer", "policy_number", "coverage_type", "coverage_amount"):
        val = getattr(body, field)
        if val is not None:
            setattr(cert, field, val.strip())
    if "effective_date" in body.model_fields_set:
        cert.effective_date = body.effective_date
    if "expiry_date" in body.model_fields_set:
        cert.expiry_date = body.expiry_date
    if body.confirmed is not None:
        if body.confirmed and cert.expiry_date is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Set an expiry date before confirming")
        cert.confirmed = body.confirmed
    elif {"expiry_date", "effective_date"} & body.model_fields_set:
        # 日期被改动（续期或纠错）后重新要求确认，避免旧确认掩盖新错误
        cert.confirmed = False
    db.commit()
    sub = db.get(Subcontractor, cert.subcontractor_id)
    return _cert_out(cert, sub.name if sub else "", date.today())


@router.delete("/certificates/{cert_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_certificate(cert_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    cert = _own_cert(db, user, cert_id)
    _delete_cert_files_and_rows(db, [cert])
    db.commit()


# ---------------- 仪表盘与提醒 ----------------
@router.get("/dashboard", response_model=DashboardOut)
def dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> DashboardOut:
    today = date.today()
    names = {s.id: s.name for s in db.query(Subcontractor).filter(Subcontractor.user_id == user.id)}
    out = DashboardOut(subcontractors=len(names))
    attention: list[CertificateOut] = []
    for c in db.query(Certificate).filter(Certificate.user_id == user.id).all():
        co = _cert_out(c, names.get(c.subcontractor_id, ""), today)
        setattr(out, co.status, getattr(out, co.status) + 1)
        if co.status in ("expired", "expiring"):
            attention.append(co)
    out.attention = sorted(attention, key=lambda x: x.expiry_date or date.max)
    return out


@router.post("/reminders/run")
def run_reminders_now(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """手动触发一次本人证件的提醒扫描（同一档位不会重复发送）。"""
    return run_reminders(db, user_id=user.id)
