"""应用配置：从环境变量加载。"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "文问"
    app_env: str = "dev"
    secret_key: str = "change-me-in-prod"

    database_url: str = "sqlite:///./wenwen.db"

    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"

    qwen_api_key: str = ""
    qwen_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    qwen_model: str = "qwen-plus"

    embedding_model: str = "BAAI/bge-small-zh-v1.5"  # MVP 轻量模型跑通；换 BAAI/bge-m3 仅改配置
    embedding_dim: int = 512

    allowed_origins_raw: str = "http://localhost:3000"  # 逗号分隔；同源部署（nginx）时 CORS 不生效

    # ===== SMTP（邮箱验证码发信；未配置时注册走开发模式，验证码直接返回页面）=====
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_user: str = ""
    smtp_pass: str = ""
    smtp_from: str = ""  # 发件人，默认取 smtp_user
    smtp_ssl: bool = True  # True=SMTPS(465)；False=STARTTLS(587)

    # ===== 邮件通道选择：smtp | gmail_api =====
    # gmail_api 复用已授权的 OAuth 凭据（client_secret.json + token.json），stdlib 实现
    email_transport: str = "smtp"
    gmail_client_secret_path: str = ""
    gmail_token_path: str = ""
    # 发件人地址。默认即授权账号；不再依赖 Gmail profile 接口（只需 gmail.send 权限）。
    gmail_from: str = "mahaoboy@gmail.com"

    # 自动化测试专用：True 时 captcha 响应回显答案。生产必须为 False。
    captcha_echo: bool = False

    # 仅本地开发：SMTP 未配置时，忘记密码接口是否回显重置链接。生产必须为 False（否则任何人都能重置他人密码）。
    password_reset_dev_echo: bool = False

    # 仅本地开发：SMTP 未配置时，注册/重发验证码接口是否回显验证码。生产必须为 False。
    dev_code_echo: bool = False

    # 站点对外地址，用于拼接密码重置邮件中的链接。例如 https://wenwenpdf.top:8443
    app_base_url: str = "http://localhost:3000"

    # ===== 承包商合规模式：到期提醒调度 =====
    # 进程内后台线程定期扫描；多进程/多副本部署时请关闭它，改用 cron 调用 scripts/run_reminders.py
    compliance_scheduler_enabled: bool = True
    compliance_scheduler_interval_minutes: int = 360

    # ===== 轻量监控 =====
    admin_key: str = ""      # 管理面板密钥（空 = 管理接口禁用）
    alert_email: str = ""    # 攻击告警收件邮箱（空 = 发到 Gmail 发件账号）

    @property
    def allowed_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins_raw.split(",") if o.strip()]

    wechat_pay_mch_id: str = ""
    wechat_pay_api_key: str = ""
    alipay_app_id: str = ""
    alipay_private_key: str = ""

    free_doc_limit: int = 3
    free_question_limit: int = 20

    # 单文件上传上限（MB）。nginx 层同步限制（client_max_body_size），双层防御
    max_upload_mb: int = 20
    buyout_doc_limit: int = 100
    buyout_question_limit: int = 200
    sub_monthly_doc_limit: int = 300
    sub_monthly_question_limit: int = 1000


@lru_cache
def get_settings() -> Settings:
    return Settings()
