import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET = "detective-dev-secret-key-change-in-production"


def _default_data_dir() -> Path:
    if os.getenv("VERCEL"):
        return Path("/tmp/detective_data")
    return Path("./data")


class Settings(BaseSettings):
    app_name: str = "The Lost & Found Detective API"
    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    secret_key: str = DEFAULT_SECRET
    enable_demo_data: bool | None = None

    @property
    def is_local(self) -> bool:
        return self.app_env in {"development", "test"} and not os.getenv("VERCEL")

    @property
    def demo_mode(self) -> bool:
        return self.is_local and self.enable_demo_data is not False

    @model_validator(mode="after")
    def validate_deployment(self):
        if not self.is_local and (
            len(self.secret_key) < 32
            or self.secret_key == DEFAULT_SECRET
            or self.secret_key.startswith("change-me")
        ):
            raise ValueError("Set a random SECRET_KEY of at least 32 characters")
        return self
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Storage & DB
    data_dir: Path = _default_data_dir()
    upload_dir: Path | None = None
    database_url: str = ""
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_publishable_key: str = ""
    supabase_service_role_key: str = ""
    supabase_secret_key: str = ""
    supabase_jwks_url: str = ""

    # Cloudflare Storage (Cloudflare Images or Cloudflare R2)
    cloudflare_account_id: str = ""
    cloudflare_images_api_token: str = ""
    cloudflare_images_account_hash: str = ""
    r2_account_id: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket_name: str = ""
    r2_public_url: str = ""

    # AI / Vision adapters
    gemini_api_key: str = ""
    gemini_model: str = Field(default="gemini-3.5-flash-lite", pattern=r"^gemini-[a-z0-9.-]+$")
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    clip_model_name: str = "openai/clip-vit-base-patch32"
    enable_yolo: bool = False
    fcm_server_key: str = ""

    # Configurable Matching Engine Weights (sum = 1.0)
    weight_image: float = 0.40
    weight_description: float = 0.25
    weight_location: float = 0.15
    weight_time: float = 0.15
    weight_category: float = 0.05

    # Configurable Matching Thresholds
    threshold_strong: float = 85.0
    threshold_possible: float = 70.0
    threshold_weak: float = 50.0
    match_window_days: int = Field(default=14, ge=1, le=90)
    match_distance_meters: int = Field(default=2000, ge=100, le=50_000)

    # Upload & rate limits
    max_upload_bytes: int = Field(default=4_000_000, gt=0)

    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if os.getenv("VERCEL"):
        s.max_upload_bytes = min(s.max_upload_bytes, 4_000_000)
    s.data_dir.mkdir(parents=True, exist_ok=True)
    if s.upload_dir is None:
        s.upload_dir = s.data_dir / "uploads"
    s.upload_dir.mkdir(parents=True, exist_ok=True)
    return s
