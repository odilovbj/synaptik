"""Settings come from environment variables only. Nothing secret has a default."""
import os
from dataclasses import dataclass, field

def _int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))

@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=lambda: os.environ.get("DATABASE_URL", ""))
    static_dir: str = field(default_factory=lambda: os.environ.get("STATIC_DIR", ""))
    secure_cookies: bool = field(default_factory=lambda: os.environ.get("INSECURE_COOKIES", "") != "1")
    open_registration: bool = field(default_factory=lambda: os.environ.get("OPEN_REGISTRATION", "1") == "1")
    admin_email: str = field(default_factory=lambda: os.environ.get("ADMIN_EMAIL", "").lower())
    behind_proxy: bool = field(default_factory=lambda: os.environ.get("BEHIND_PROXY", "") == "1")
    ai_key: str = field(default_factory=lambda: os.environ.get("ANTHROPIC_API_KEY", ""), repr=False)
    ai_url: str = field(default_factory=lambda: os.environ.get("AI_URL", "https://api.anthropic.com/v1/messages"))
    ai_model: str = field(default_factory=lambda: os.environ.get("AI_MODEL", ""))
    ai_daily_per_user: int = field(default_factory=lambda: _int("AI_DAILY_REQUESTS_PER_USER", 20))
    ai_monthly_tokens: int = field(default_factory=lambda: _int("AI_MONTHLY_TOKENS", 2_000_000))
    contact_email: str = field(default_factory=lambda: os.environ.get("CONTACT_EMAIL", ""))
    session_days: int = field(default_factory=lambda: _int("SESSION_DAYS", 30))

    @property
    def ai_on(self) -> bool:
        return bool(self.ai_key and self.ai_model)
