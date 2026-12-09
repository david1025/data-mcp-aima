import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse


class SettingsError(Exception):
    pass


def _load_local_env(path: Path) -> None:
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue
        key, value = text.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def _supported(url: str) -> None:
    scheme = urlparse(url.replace("+", "://", 1) if url.startswith("sqlite") else url).scheme
    # sqlalchemy urls: sqlite:///path, mysql+pymysql://
    if url.startswith("sqlite:") or url.startswith("mysql+pymysql:"):
        return
    if scheme in {"sqlite", "mysql"}:
        return
    raise SettingsError("业务库和控制面只接受 MySQL。本地演示和测试可以使用 sqlite 驱动。")


@dataclass(frozen=True)
class Settings:
    platform_url: str
    business_url: str
    license_file: Path
    license_public_key: Path
    download_secret: bytes
    export_dir: Path
    download_ttl_seconds: int
    public_base_url: str
    data_dir: Path

    @classmethod
    def from_env(cls, root: Path | None = None) -> "Settings":
        root = root or Path.cwd()
        _load_local_env(root / "var" / "local.env")
        data = Path(os.environ.get("WEALTH_DATA_DIR", root / "var"))
        data.mkdir(parents=True, exist_ok=True)
        secret_file = Path(os.environ.get("DOWNLOAD_SIGNING_KEY_FILE", data / "download.key"))
        if secret_file.exists():
            secret = secret_file.read_bytes()
        else:
            secret = os.urandom(32)
            secret_file.write_bytes(secret)
            secret_file.chmod(0o600)
        if len(secret) < 32:
            raise SettingsError("下载签名密钥至少 32 字节")
        platform = os.environ.get("PLATFORM_DATABASE_URL", f"sqlite:///{data / 'platform.db'}")
        business = os.environ.get("BUSINESS_DATABASE_URL", f"sqlite:///{data / 'business.db'}")
        _supported(platform)
        _supported(business)
        from .databases import assert_separate
        assert_separate(platform, business)
        export_dir = Path(os.environ.get("EXPORT_DIR", data / "exports"))
        export_dir.mkdir(parents=True, exist_ok=True)
        return cls(
            platform_url=platform,
            business_url=business,
            license_file=Path(os.environ.get("LICENSE_FILE", data / "license.json")),
            license_public_key=Path(os.environ.get("LICENSE_PUBLIC_KEY_FILE", data / "license-public.pem")),
            download_secret=secret,
            export_dir=export_dir,
            download_ttl_seconds=int(os.environ.get("DOWNLOAD_TTL_SECONDS", "1800")),
            public_base_url=os.environ.get("PUBLIC_BASE_URL", "http://127.0.0.1:8080").rstrip("/"),
            data_dir=data,
        )
