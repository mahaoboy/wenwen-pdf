"""Pydantic 请求/响应模型。"""
from datetime import date

from pydantic import BaseModel, EmailStr, field_validator


def _blank_to_none(v):
    """表单里留空的邮箱传来 ""，视为未填而不是格式错误。"""
    return None if isinstance(v, str) and not v.strip() else v


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    captcha_id: str
    captcha_code: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    captcha_id: str
    captcha_code: str


class VerifyEmailRequest(BaseModel):
    email: EmailStr
    code: str


class ResendRequest(BaseModel):
    email: EmailStr
    code: str = ""  # 占位（重发逻辑不使用邮箱验证码）
    captcha_id: str
    captcha_code: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr
    captcha_id: str
    captcha_code: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class ForgotPasswordResponse(BaseModel):
    email: str
    smtp_configured: bool
    # 开发模式（SMTP 未配置）：重置链接直接返回页面，明确标注；生产恒为 None
    dev_reset_url: str | None = None


class RegisterResponse(BaseModel):
    email: str
    verification_required: bool
    smtp_configured: bool
    # 开发模式（SMTP 未配置）才返回验证码本身；生产恒为 None
    dev_code: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class DocumentOut(BaseModel):
    id: int
    filename: str
    status: str
    page_count: int
    chunk_count: int
    summary: str = ""
    suggestions: list[str] = []

    model_config = {"from_attributes": True}


class Citation(BaseModel):
    chunk_id: str
    page: int
    snippet: str


class ChatRequest(BaseModel):
    document_id: int
    question: str
    # 多轮会话 ID：不传则新建并返回；传同一 ID 即延续上下文
    session_id: str | None = None


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    session_id: str
    # "llm" = DeepSeek 生成；"extractive" = 未配置 Key 的原文摘录降级
    mode: str = "llm"


class QuotaOut(BaseModel):
    plan: str
    doc_used: int
    doc_limit: int
    question_used: int
    question_limit: int


# ===== 承包商合规模式 =====
class SubcontractorIn(BaseModel):
    name: str
    contact_email: EmailStr | None = None
    trade: str = ""

    @field_validator("contact_email", mode="before")
    @classmethod
    def _empty_email(cls, v):
        return _blank_to_none(v)


class SubcontractorPatch(BaseModel):
    name: str | None = None
    contact_email: EmailStr | None = None
    trade: str | None = None

    @field_validator("contact_email", mode="before")
    @classmethod
    def _empty_email(cls, v):
        return _blank_to_none(v)


class SubcontractorOut(BaseModel):
    id: int
    name: str
    contact_email: str
    trade: str
    # 该分包商证件里最差的状态：expired > expiring > needs_review > valid；无证件为 no_certificate
    worst_status: str = "no_certificate"
    certificate_count: int = 0


class CertificateOut(BaseModel):
    id: int
    subcontractor_id: int
    subcontractor_name: str = ""
    filename: str
    extract_status: str
    extract_method: str = ""
    insurer: str = ""
    policy_number: str = ""
    coverage_type: str = ""
    coverage_amount: str = ""
    effective_date: date | None = None
    expiry_date: date | None = None
    candidate_dates: list[date] = []
    confirmed: bool = False
    status: str = "needs_review"  # needs_review / valid / expiring / expired
    days_left: int | None = None


class CertificatePatch(BaseModel):
    insurer: str | None = None
    policy_number: str | None = None
    coverage_type: str | None = None
    coverage_amount: str | None = None
    effective_date: date | None = None
    expiry_date: date | None = None
    confirmed: bool | None = None


class DashboardOut(BaseModel):
    valid: int = 0
    expiring: int = 0
    expired: int = 0
    needs_review: int = 0
    subcontractors: int = 0
    attention: list[CertificateOut] = []  # 已过期 + 即将到期，按到期日升序
