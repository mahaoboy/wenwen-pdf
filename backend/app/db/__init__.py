"""数据库模型：用户、文档、对话消息、额度，以及承包商合规模式（分包商、证件、提醒记录）。"""
from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    plan: Mapped[str] = mapped_column(String(32), default="free")  # free / buyout / monthly / yearly
    # BYOK：用户自备 DeepSeek API Key（优先于全局配置；MVP 本地部署明文存储，生产需加密）
    deepseek_api_key: Mapped[str] = mapped_column(String(255), default="")
    # 邮箱验证：注册后需验证邮箱才能登录；存量用户迁移时回填为已验证
    email_verified: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    docs: Mapped[list["Document"]] = relationship(back_populates="user")


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    filename: Mapped[str] = mapped_column(String(512))
    file_path: Mapped[str] = mapped_column(String(1024))
    status: Mapped[str] = mapped_column(String(32), default="pending")  # pending/parsing/ready/error
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    # 解析完成后由 LLM 生成的文档摘要与动态建议问题（增值首屏；无 Key 时留空）
    summary: Mapped[str] = mapped_column(Text, default="")
    suggestions: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    user: Mapped["User"] = relationship(back_populates="docs")
    messages: Mapped[list["Message"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    session_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    role: Mapped[str] = mapped_column(String(16))  # user / assistant
    content: Mapped[str] = mapped_column(Text)
    # 引用映射：JSON 字符串，[{"chunk_id":..., "page":..., "snippet":...}]
    citations: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    document: Mapped["Document"] = relationship(back_populates="messages")


class Chunk(Base):
    """切片：引用溯源的最小单元，位置信息供前端跳转高亮。"""

    __tablename__ = "chunks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # {doc_id}-c{序号}
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer, default=0)
    page: Mapped[int] = mapped_column(Integer)
    char_start: Mapped[int] = mapped_column(Integer, default=0)  # 页内字符偏移
    char_end: Mapped[int] = mapped_column(Integer, default=0)
    bbox_json: Mapped[str] = mapped_column(Text, default="[]")  # [x0, y0, x1, y1]
    text: Mapped[str] = mapped_column(Text)
    snippet: Mapped[str] = mapped_column(String(160), default="")


class QuotaUsage(Base):
    """用户额度用量追踪（提问次数；文档数按 documents 表实时统计）。"""

    __tablename__ = "quota_usage"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    question_count: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class MetricsEvent(Base):
    """轻量监控事件：注册/登录/问答/上传/攻击尝试等，一行一事件。"""

    __tablename__ = "metrics_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)
    event_type: Mapped[str] = mapped_column(String(48), index=True)
    ip: Mapped[str] = mapped_column(String(64), default="", index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    meta: Mapped[str] = mapped_column(Text, default="{}")


class Subcontractor(Base):
    """承包商合规模式：总包商（User）名下的分包商。"""

    __tablename__ = "subcontractors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    contact_email: Mapped[str] = mapped_column(String(255), default="")
    trade: Mapped[str] = mapped_column(String(64), default="")  # 工种，如 electrical / plumbing
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Certificate(Base):
    """保险证明等合规证件：PDF 提取出的字段，经用户确认后才用于提醒。"""

    __tablename__ = "certificates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    subcontractor_id: Mapped[int] = mapped_column(ForeignKey("subcontractors.id"), index=True)
    filename: Mapped[str] = mapped_column(String(512))
    file_path: Mapped[str] = mapped_column(String(1024))
    # pending → extracting → extracted / error
    extract_status: Mapped[str] = mapped_column(String(32), default="pending")
    extract_method: Mapped[str] = mapped_column(String(16), default="")  # llm / heuristic
    insurer: Mapped[str] = mapped_column(String(255), default="")
    policy_number: Mapped[str] = mapped_column(String(128), default="")
    coverage_type: Mapped[str] = mapped_column(String(128), default="")
    coverage_amount: Mapped[str] = mapped_column(String(64), default="")
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # 提取出的全部候选日期（JSON 列表，ISO 格式），供用户确认时参考
    candidate_dates: Mapped[str] = mapped_column(Text, default="[]")
    # 用户确认后才进入提醒；修改任一关键字段会保持 confirmed=True（由用户自己改的即视为确认）
    confirmed: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ReminderLog(Base):
    """提醒发送记录：同一证件同一档位（30/14/7/0 天）只发一次。"""

    __tablename__ = "reminder_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    certificate_id: Mapped[int] = mapped_column(ForeignKey("certificates.id"), index=True)
    threshold_days: Mapped[int] = mapped_column(Integer)  # 30 / 14 / 7 / 0（已过期）
    # 提醒针对的到期日：证件续期改了日期后，新到期日会重新进入提醒节奏
    expiry_date: Mapped[date] = mapped_column(Date)
    to_email: Mapped[str] = mapped_column(String(255), default="")
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
