"""Settings come from environment variables only. Nothing secret has a default. docs/ENVIRONMENT_VARIABLES.md explains each one."""
import os
from dataclasses import dataclass, field


def _env(name: str, default: str = ""):
    return field(default_factory=lambda: os.environ.get(name, default))


def _secret(name: str):
    return field(default_factory=lambda: os.environ.get(name, ""), repr=False)


def _int(name: str, default: int):
    return field(default_factory=lambda: int(os.environ.get(name) or default))


def _flag(name: str, default: bool):
    return field(default_factory=lambda: (os.environ.get(name) or ("1" if default else "0")) == "1")


@dataclass(frozen=True)
class Settings:
    environment: str = _env("ENVIRONMENT", "production")
    database_url: str = _secret("DATABASE_URL")
    static_dir: str = _env("STATIC_DIR")
    # Render tells a service its own address, so nobody has to type it.
    site_url: str = field(default_factory=lambda: os.environ.get("SITE_URL") or os.environ.get("RENDER_EXTERNAL_URL", ""))
    secure_cookies: bool = field(default_factory=lambda: os.environ.get("INSECURE_COOKIES", "") != "1")
    behind_proxy: bool = _flag("BEHIND_PROXY", False)
    open_registration: bool = _flag("OPEN_REGISTRATION", True)
    admin_email: str = field(default_factory=lambda: os.environ.get("ADMIN_EMAIL", "").strip().lower())
    session_days: int = _int("SESSION_DAYS", 30)
    # Requests that one address may send in a minute. A whole school can share one address, so this is high. 0 turns it off.
    requests_per_minute: int = _int("REQUESTS_PER_MINUTE", 1800)
    # Seals secrets that an administrator saves in the control center, such as the AI key.
    secret_key: str = _secret("SECRET_KEY")
    # AI: the control center can set these too. A value saved there wins over the environment.
    ai_key: str = _secret("ANTHROPIC_API_KEY")
    ai_url: str = _env("AI_URL")
    ai_model: str = _env("AI_MODEL")
    ai_daily_per_user: int = _int("AI_DAILY_REQUESTS_PER_USER", 20)
    ai_monthly_tokens: int = _int("AI_MONTHLY_TOKENS", 2_000_000)
    contact_email: str = _env("CONTACT_EMAIL")
    # E-mail
    smtp_host: str = _env("SMTP_HOST")
    smtp_port: int = _int("SMTP_PORT", 587)
    smtp_user: str = _env("SMTP_USER")
    smtp_password: str = _secret("SMTP_PASSWORD")
    smtp_from: str = _env("SMTP_FROM")
    smtp_tls: str = _env("SMTP_TLS", "starttls")  # starttls, ssl or none
    mail_dir: str = _env("MAIL_DIR")  # for development: writes messages to this folder instead of sending them
    # Files
    file_max_mb: int = _int("FILE_MAX_MB", 10)
    file_quota_mb: int = _int("FILE_QUOTA_MB", 200)
    clamd_host: str = _env("CLAMD_HOST")  # host:port of a ClamAV daemon
    # Background work: "inline" runs a worker inside the web process, "separate" expects `python -m synaptik_server worker`
    worker: str = _env("WORKER", "inline")
    release: str = _env("RELEASE")

    @property
    def mail_on(self) -> bool:
        return bool((self.smtp_host and self.smtp_from) or self.mail_dir)
