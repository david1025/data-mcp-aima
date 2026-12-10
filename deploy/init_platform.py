"""首次部署时初始化客户控制库。"""

from getpass import getpass

from sqlalchemy import select

from wealth_mcp import db
from wealth_mcp.business import probe
from wealth_mcp.models import AdminAccount
from wealth_mcp.security import hash_password
from wealth_mcp.service import AppState, publish_draft, sync_draft
from wealth_mcp.settings import Settings


def main() -> None:
    settings = Settings.from_env()
    if not settings.require_license:
        raise SystemExit("请在启用客户许可校验的部署容器内运行初始化。")
    state = AppState(settings)
    probe(state.business)
    with db.platform_session(state.sessions) as session:
        admin = session.scalar(select(AdminAccount.username).where(
            AdminAccount.role == "administrator", AdminAccount.enabled.is_(True),
        ).limit(1))
        if not admin:
            if session.get(AdminAccount, "admin") is not None:
                raise SystemExit("控制库已有同名账号，请通过原部署的管理员恢复流程处理。")
            password = getpass("首次部署，请输入管理员 admin 的口令（至少 12 个字符）：")
            if len(password) < 12 or password == "local-admin-password":
                raise SystemExit("请设置独立的管理员口令。")
            if password != getpass("确认口令："):
                raise SystemExit("两次输入的口令不同。")
            session.add(AdminAccount(
                username="admin", display_name="系统管理员", role="administrator", enabled=True,
                password_hash=hash_password(password), must_change_password=False, failed_logins=0, revision=1,
            ))
            admin = "admin"
        if not db.catalog_head(session).published_revision:
            sync_draft(state, session)
            publish_draft(state, session)
    print(f"控制库已就绪。管理员用户名：{admin}。请在后台签发客户调用令牌。")


if __name__ == "__main__":
    main()
