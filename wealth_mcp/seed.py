"""准备本地演示库、开发许可和管理员。生产环境不要使用这里生成的开发密钥。"""

import json

from .aima_tables import AIMA_SYNC_TABLES
from .db import make_engine
from .fixture import load_sample
from .license import generate_keypair, sign_document
from .models import AdminAccount
from .security import hash_password
from .server import create_app
from .service import issue_token, publish_draft, sync_draft
from .settings import Settings
from . import db

DEV_PASSWORD = "local-admin-password"
# 样本库仍用短表名。爱玛同步库用完整表名，两套都放进开发许可，未建出来的表不会被同步进去。
TABLES = list(dict.fromkeys([
    "lh_dc_wealth_product",
    "lh_dc_wealth_sub_product",
    "lh_dc_wealth_product_net_worth_history_2025",
    "lh_dc_wealth_product_net_worth_history_2026",
    "lh_dc_wealth_annualized_simple_return_2025",
    "lh_dc_wealth_annualized_simple_return_2026",
    "product_net_worth_history_2025",
    "product_net_worth_history_2026",
    "annualized_simple_return_2026",
    *AIMA_SYNC_TABLES,
]))


def write_dev_license(settings: Settings) -> None:
    private_path = settings.data_dir / "dev-license-private.pem"
    if not private_path.exists():
        private, public = generate_keypair()
        private_path.write_bytes(private)
        private_path.chmod(0o600)
        settings.license_public_key.write_bytes(public)
    private = private_path.read_bytes()
    if not settings.license_public_key.exists():
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat, load_pem_private_key
        key = load_pem_private_key(private, password=None)
        settings.license_public_key.write_bytes(key.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo))
    document = sign_document({
        "customer": "本地演示上市公司",
        "issued_at": "2026-01-01",
        "expires_on": "2027-12-31",
        "tables": TABLES,
        "packages": ["product", "share", "nav", "disclosed_return"],
    }, private)
    settings.license_file.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    settings = Settings.from_env()
    if settings.business_url.startswith("sqlite"):
        engine = make_engine(settings.business_url)
        from sqlalchemy import text
        with engine.connect() as connection:
            ready = connection.execute(text(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'lh_dc_wealth_product'"
            )).first()
        if ready is None:
            load_sample(engine)
    else:
        print("理财库是外部 MySQL，跳过样本写入。请使用只读账号，不要在理财库建控制面表。")
    write_dev_license(settings)
    app = create_app(settings)
    state = app.state.wealth
    with db.platform_session(state.sessions) as session:
        if session.get(AdminAccount, "admin") is None:
            session.add(AdminAccount(
                username="admin", display_name="系统管理员", role="administrator", enabled=True,
                password_hash=hash_password(DEV_PASSWORD), must_change_password=False, failed_logins=0, revision=1,
            ))
        sync_draft(state, session)
        publish_draft(state, session)
        _caller, raw = issue_token(session, display_name="资金部 Agent", department="资金部", expires_at=None, allowed_reports=[])
        token_path = settings.data_dir / "dev-token.txt"
        token_path.write_text(raw + "\n", encoding="utf-8")
        token_path.chmod(0o600)
    print("管理员 admin")
    print("口令", DEV_PASSWORD)
    print("调用令牌已写入", settings.data_dir / "dev-token.txt")
    print("启动 python -m wealth_mcp")


if __name__ == "__main__":
    main()
