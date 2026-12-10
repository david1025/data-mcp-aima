"""管理后台 API、MCP 和文件下载。"""

import json
from datetime import timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import db
from .clock import utcnow
from .errors import ServiceError
from .models import AdminAccount, AdminSession, AuditEvent, CallerToken, ExportJob
from .portfolio import PortfolioQuery, TOOL as PORTFOLIO_TOOL, TOOL_NAME as PORTFOLIO_TOOL_NAME, query_portfolio
from .reports import REPORT_META
from .security import hash_password, new_csrf, new_token, token_digest, verify_password
from .service import (
    AppState, audit, authenticate_caller, caller_view, execute, import_dictionary, issue_token, licensed_packages,
    licensed_tables, open_export, overview, publish_draft, require_generic_query, run_probe, source_view, sync_draft,
)
from .settings import Settings

SESSION_HOURS = 8
LOCK_AFTER = 5
LOCK_MINUTES = 15
COOKIE = "wealth_session"


class LoginBody(BaseModel):
    username: str
    password: str


class PasswordBody(BaseModel):
    password: str


class TokenBody(BaseModel):
    display_name: str = Field(min_length=1, max_length=96)
    department: str = ""
    expires_at: str | None = None
    allowed_reports: list[str] = Field(default_factory=list)


class AdminBody(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    display_name: str = Field(min_length=1, max_length=96)
    role: str
    password: str


class SettingsBody(BaseModel):
    download_ttl_seconds: int = Field(ge=60, le=86400)
    retention_days: int = Field(ge=1, le=90)
    share_limit: int = Field(ge=1, le=2000)
    display_note: str = Field(default="", max_length=200)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    state = AppState(settings)
    app = FastAPI(title="理财数据 MCP", version="0.1.0")
    app.state.wealth = state

    def session_dep() -> Session:
        with db.platform_session(state.sessions) as session:
            yield session

    def error_response(exc: ServiceError) -> JSONResponse:
        return JSONResponse(exc.body(), status_code=exc.status)

    def current_session(request: Request, session: Session = Depends(session_dep)) -> tuple[AdminSession, AdminAccount]:
        raw = request.cookies.get(COOKIE, "")
        record = session.get(AdminSession, token_digest(raw)) if raw else None
        now = utcnow()
        expires = record.expires_at if record else None
        if expires is not None and expires.tzinfo is None:
            from datetime import timezone
            expires = expires.replace(tzinfo=timezone.utc)
        if record is None or expires <= now:
            raise HTTPException(401, "请重新登录")
        account = session.get(AdminAccount, record.username)
        if account is None or not account.enabled:
            raise HTTPException(401, "请重新登录")
        return record, account

    def require_admin(request: Request, identity=Depends(current_session), session: Session = Depends(session_dep)) -> AdminAccount:
        record, account = identity
        if account.must_change_password and request.url.path not in {"/api/v1/session/password", "/api/v1/session/logout"}:
            raise HTTPException(403, "请先修改口令")
        if request.method in {"POST", "PUT", "DELETE"}:
            header = request.headers.get("x-csrf-token", "")
            if not header or header != record.csrf_token:
                raise HTTPException(403, "页面已过期，请刷新后再提交")
        if account.role != "administrator" and request.method != "GET" and request.url.path not in {"/api/v1/session/logout", "/api/v1/session/password"}:
            raise HTTPException(403, "审计员不能修改配置")
        if account.role != "administrator" and request.url.path.startswith("/api/v1/tokens"):
            raise HTTPException(403, "审计员不能查看调用令牌")
        if account.role != "administrator" and request.url.path.startswith("/api/v1/catalog"):
            raise HTTPException(403, "审计员不能修改字典")
        if account.role != "administrator" and request.url.path.startswith("/api/v1/admins"):
            raise HTTPException(403, "审计员不能管理账号")
        return account

    @app.exception_handler(ServiceError)
    async def service_error(_request: Request, exc: ServiceError):
        return error_response(exc)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/api/v1/session")
    def login(body: LoginBody, response: Response, session: Session = Depends(session_dep)):
        account = session.get(AdminAccount, body.username)
        now = utcnow()
        locked = account.locked_until if account else None
        if locked is not None and locked.tzinfo is None:
            from datetime import timezone
            locked = locked.replace(tzinfo=timezone.utc)
        if account is None or not account.enabled:
            audit(session, "anonymous", body.username, "session.login", "error", {"reason": "unknown"})
            raise HTTPException(401, "账号或口令不正确")
        if locked and locked > now:
            raise HTTPException(423, "账号已临时锁定，请稍后再试")
        if not verify_password(body.password, account.password_hash):
            account.failed_logins += 1
            if account.failed_logins >= LOCK_AFTER:
                account.locked_until = now + timedelta(minutes=LOCK_MINUTES)
                account.failed_logins = 0
            audit(session, "admin", account.username, "session.login", "error", {})
            raise HTTPException(401, "账号或口令不正确")
        account.failed_logins = 0
        account.locked_until = None
        raw = new_token()
        csrf = new_csrf()
        session.add(AdminSession(
            token_hash=token_digest(raw), username=account.username, role=account.role, csrf_token=csrf,
            expires_at=now + timedelta(hours=SESSION_HOURS),
        ))
        audit(session, "admin", account.username, "session.login", "ok", {})
        response.set_cookie(
            COOKIE, raw, httponly=True, samesite="lax", max_age=SESSION_HOURS * 3600, path="/",
            secure=settings.public_base_url.startswith("https://"),
        )
        return {"username": account.username, "display_name": account.display_name, "role": account.role,
                "must_change_password": account.must_change_password, "csrf_token": csrf}

    @app.post("/api/v1/session/logout")
    def logout(response: Response, request: Request, session: Session = Depends(session_dep)):
        raw = request.cookies.get(COOKIE, "")
        record = session.get(AdminSession, token_digest(raw)) if raw else None
        if record is not None:
            audit(session, "admin", record.username, "session.logout", "ok", {})
            session.delete(record)
        response.delete_cookie(COOKIE, path="/")
        return {"ok": True}

    @app.get("/api/v1/me")
    def me(identity=Depends(current_session)):
        record, account = identity
        return {"username": account.username, "display_name": account.display_name, "role": account.role,
                "must_change_password": account.must_change_password, "csrf_token": record.csrf_token}

    @app.post("/api/v1/session/password")
    def change_password(body: PasswordBody, request: Request, identity=Depends(current_session), session: Session = Depends(session_dep)):
        record, account = identity
        if request.headers.get("x-csrf-token") != record.csrf_token:
            raise HTTPException(403, "页面已过期，请刷新后再提交")
        try:
            account.password_hash = hash_password(body.password)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        account.must_change_password = False
        account.revision += 1
        audit(session, "admin", account.username, "session.password", "ok", {})
        return {"ok": True}

    @app.get("/api/v1/overview")
    def overview_route(account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        return overview(state, session)

    @app.get("/api/v1/source")
    def source_route(account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        return source_view(state, db.site_state(session))

    @app.post("/api/v1/source/test")
    def source_test(account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        result = run_probe(state, session)
        audit(session, "admin", account.username, "source.test", "ok" if result["ok"] else "error", {"latency_ms": result["latency_ms"]})
        return result

    @app.post("/api/v1/source/sync")
    def source_sync(account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        draft = sync_draft(state, session)
        audit(session, "admin", account.username, "catalog.sync", "ok", {"tables": len(draft.get("tables", []))})
        return {"draft": draft}

    @app.get("/api/v1/entitlements")
    def entitlements(account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        head = db.catalog_head(session)
        draft = head.draft_body or {}
        license_doc = state.license
        return {
            "customer": license_doc.customer if license_doc else "",
            "issued_at": license_doc.issued_at.isoformat() if license_doc else None,
            "expires_on": license_doc.expires_on.isoformat() if license_doc else None,
            "valid": license_doc is not None,
            "reason": state.license_error,
            "packages": license_doc.packages if license_doc else [],
            "tables": license_doc.tables if license_doc else [],
            "unauthorized_tables": draft.get("unauthorized_tables", []),
        }

    @app.get("/api/v1/catalog")
    def get_catalog(account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        from .catalog import parse_catalog
        head = db.catalog_head(session)
        draft = parse_catalog(head.draft_body or {}).model_dump(mode="json")
        return {"revision": head.published_revision, "published_at": head.published_at.isoformat() if head.published_at else None, "draft": draft}

    @app.put("/api/v1/catalog/draft")
    def save_draft(body: dict, account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        from .catalog import parse_catalog
        try:
            draft = parse_catalog(body)
        except Exception as exc:
            raise HTTPException(422, "字典草稿无效") from exc
        head = db.catalog_head(session)
        head.draft_body = draft.model_dump(mode="json")
        audit(session, "admin", account.username, "catalog.draft", "ok", {})
        return {"draft": head.draft_body}

    @app.post("/api/v1/catalog/import/preview")
    async def catalog_import_preview(file: UploadFile = File(...), account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        return import_dictionary(state, session, await file.read(), file.filename or "", apply=False)

    @app.post("/api/v1/catalog/import")
    async def catalog_import(file: UploadFile = File(...), account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        diff = import_dictionary(state, session, await file.read(), file.filename or "", apply=True)
        audit(session, "admin", account.username, "catalog.import", "ok", {"rows": diff["rows"], "changes": diff.get("change_count", len(diff["changes"]))})
        return diff

    @app.get("/api/v1/catalog/coverage")
    def catalog_coverage(account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        from .catalog import parse_catalog
        from .datasets import coverage_report
        head = db.catalog_head(session)
        draft = parse_catalog(head.draft_body or {})
        names = licensed_tables(state)
        if names is None:
            names = {table.name for table in draft.tables}
        return coverage_report(draft, names)

    @app.get("/api/v1/reports/templates")
    def report_templates(account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        from .analysis import dashboard_templates
        return dashboard_templates()

    @app.post("/api/v1/catalog/publish")
    def catalog_publish(account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        revision = publish_draft(state, session)
        audit(session, "admin", account.username, "catalog.publish", "ok", {"revision": revision})
        return {"revision": revision}

    @app.get("/api/v1/reports")
    def reports_route(account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        from .catalog import parse_catalog
        from .reports import report_catalog
        head = db.catalog_head(session)
        if not head.published_body:
            return []
        return report_catalog(licensed_packages(state), parse_catalog(head.published_body))

    @app.post("/api/v1/reports/{report_id}/preview")
    def preview(report_id: str, body: dict, account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        caller = {"subject": f"admin:{account.username}", "display_name": account.display_name, "revision": account.revision, "allowed_reports": []}
        result = execute(state, session, caller, {**body, "report_id": report_id}, actor_type="admin", preview=True)
        return result

    @app.get("/api/v1/tokens")
    def list_tokens(account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        items = session.scalars(select(CallerToken).order_by(CallerToken.created_at.desc())).all()
        return [caller_view(item) for item in items]

    @app.post("/api/v1/tokens")
    def create_token(body: TokenBody, account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        allowed = _clean_reports(body.allowed_reports)
        expires = _parse_expiry(body.expires_at)
        caller, raw = issue_token(session, display_name=body.display_name.strip(), department=body.department.strip(), expires_at=expires, allowed_reports=allowed)
        audit(session, "admin", account.username, "token.create", "ok", {"subject": caller.subject, "allowed_reports": allowed})
        return {"token": raw, "caller": caller_view(caller)}

    @app.post("/api/v1/tokens/{subject}/rotate")
    def rotate_token(subject: str, account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        caller = session.get(CallerToken, subject)
        if caller is None:
            raise HTTPException(404, "调用令牌不存在")
        raw = new_token()
        caller.token_sha256 = token_digest(raw)
        caller.revision += 1
        caller.enabled = True
        audit(session, "admin", account.username, "token.rotate", "ok", {"subject": subject, "revision": caller.revision})
        return {"token": raw, "caller": caller_view(caller)}

    @app.post("/api/v1/tokens/{subject}/disable")
    def disable_token(subject: str, account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        caller = session.get(CallerToken, subject)
        if caller is None:
            raise HTTPException(404, "调用令牌不存在")
        caller.enabled = False
        caller.revision += 1
        audit(session, "admin", account.username, "token.disable", "ok", {"subject": subject, "revision": caller.revision})
        return caller_view(caller)

    @app.get("/api/v1/exports")
    def list_exports(account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        items = session.scalars(select(ExportJob).order_by(ExportJob.created_at.desc()).limit(200)).all()
        return [{
            "id": item.id, "caller_subject": item.caller_subject, "report_id": item.report_id, "format": item.format,
            "status": item.status, "row_count": item.row_count, "size_bytes": item.size_bytes, "error": item.error,
            "created_at": item.created_at.isoformat() if item.created_at else None,
            "expires_at": item.expires_at.isoformat() if item.expires_at else None,
        } for item in items]

    @app.get("/api/v1/audit")
    def list_audit(account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep), action: str = "", actor: str = ""):
        query = select(AuditEvent).order_by(AuditEvent.id.desc()).limit(200)
        if action:
            query = query.where(AuditEvent.action == action)
        if actor:
            query = query.where(AuditEvent.actor == actor)
        items = session.scalars(query).all()
        return [{
            "id": item.id, "at": item.at.isoformat() if item.at else None, "actor_type": item.actor_type,
            "actor": item.actor, "action": item.action, "outcome": item.outcome, "detail": item.detail,
        } for item in items]

    @app.get("/api/v1/admins")
    def list_admins(account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        items = session.scalars(select(AdminAccount).order_by(AdminAccount.username)).all()
        return [_admin_view(item) for item in items]

    @app.post("/api/v1/admins")
    def create_admin(body: AdminBody, account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        if body.role not in {"administrator", "auditor"}:
            raise HTTPException(422, "角色只能是管理员或审计员")
        if session.get(AdminAccount, body.username) is not None:
            raise HTTPException(409, "账号已存在")
        try:
            password_hash = hash_password(body.password)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        created = AdminAccount(
            username=body.username, display_name=body.display_name, role=body.role, enabled=True,
            password_hash=password_hash, must_change_password=True, failed_logins=0, revision=1,
        )
        session.add(created)
        audit(session, "admin", account.username, "admin.create", "ok", {"username": body.username, "role": body.role})
        return _admin_view(created)

    @app.post("/api/v1/admins/{username}/disable")
    def disable_admin(username: str, account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        if username == account.username:
            raise HTTPException(422, "不能停用当前登录账号")
        target = session.get(AdminAccount, username)
        if target is None:
            raise HTTPException(404, "账号不存在")
        target.enabled = False
        for item in session.scalars(select(AdminSession).where(AdminSession.username == username)).all():
            session.delete(item)
        audit(session, "admin", account.username, "admin.disable", "ok", {"username": username})
        return _admin_view(target)

    @app.get("/api/v1/settings")
    def get_settings(account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        site = db.site_state(session)
        return {
            "download_ttl_seconds": site.download_ttl_seconds,
            "retention_days": site.retention_days,
            "share_limit": site.share_limit,
            "display_note": site.display_note,
            "public_base_url": state.settings.public_base_url,
            "mcp_url": state.settings.public_base_url + "/mcp",
            "customer": state.license.customer if state.license else "",
        }

    @app.put("/api/v1/settings")
    def put_settings(body: SettingsBody, account: AdminAccount = Depends(require_admin), session: Session = Depends(session_dep)):
        site = db.site_state(session)
        site.download_ttl_seconds = body.download_ttl_seconds
        site.retention_days = body.retention_days
        site.share_limit = body.share_limit
        site.display_note = body.display_note
        audit(session, "admin", account.username, "settings.update", "ok", body.model_dump())
        return {"ok": True}

    @app.get("/api/v1/skill")
    def skill_file(account: AdminAccount = Depends(require_admin)):
        path = Path(__file__).resolve().parent / "skill.md"
        return FileResponse(path, filename="wealth-report-skill.md", media_type="text/markdown")

    @app.get("/exports/{export_id}")
    def download(export_id: str, token: str, session: Session = Depends(session_dep)):
        path, media, filename = open_export(state, session, export_id, token)
        audit(session, "caller", export_id, "export.download", "ok", {"export_id": export_id})
        return FileResponse(path, media_type=media, filename=filename)

    @app.post("/mcp")
    async def mcp(request: Request, authorization: str = Header(default=""), session: Session = Depends(session_dep)):
        scheme, _, raw = authorization.partition(" ")
        if scheme.lower() != "bearer" or not raw:
            return JSONResponse({"code": "unauthorized", "message": "需要调用令牌"}, status_code=401)
        try:
            caller = authenticate_caller(session, raw.strip())
        except ServiceError as exc:
            return error_response(exc)
        message = await request.json()
        response = _mcp_message(state, session, caller, message)
        if response is None:
            return Response(status_code=202)
        return response

    dist = Path(__file__).resolve().parents[1] / "web" / "dist"
    if dist.exists():
        app.mount("/", StaticFiles(directory=dist, html=True), name="web")
    return app


def _clean_reports(reports: list[str]) -> list[str]:
    known = set(REPORT_META) | {"query_dataset"}
    unknown = [item for item in reports if item not in known]
    if unknown:
        raise HTTPException(422, "包含未知报表")
    return reports


def _parse_expiry(value: str | None):
    if not value:
        return None
    from datetime import datetime
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(422, "到期时间格式无效") from exc
    if parsed.tzinfo is None:
        from datetime import timezone
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _admin_view(account: AdminAccount) -> dict:
    return {"username": account.username, "display_name": account.display_name, "role": account.role, "enabled": account.enabled,
            "must_change_password": account.must_change_password}


def _mcp_message(state: AppState, session: Session, caller: CallerToken, message: dict):
    method = message.get("method")
    request_id = message.get("id")
    if request_id is None:
        return None
    caller_payload = {
        "subject": caller.subject,
        "display_name": caller.display_name,
        "revision": caller.revision,
        "allowed_reports": caller.allowed_reports or [],
    }
    if method == "initialize":
        return _rpc(request_id, {
            "protocolVersion": "2025-03-26",
            "capabilities": {"tools": {"listChanged": False}, "prompts": {"listChanged": False}},
            "serverInfo": {"name": "wealth-mcp", "version": "0.1.0"},
            "instructions": "先用 search_catalog 按业务词找字段，用 describe_dataset 确认粒度，再用 query_dataset 取数或 export_result 导出。客户清单用 resolve_products。净值、收益率也可以用原有快捷工具。产品画像和候选对比用 run_dashboard。问爱玛公司当前理财用 query_aima_portfolio，按返回的正式持仓或台账口径说明。爱玛持仓明细、周报和月报用 query_aima_*，读的是已经算好的宽表，不要再年化。机构简称用 resolve_channel_abbreviation。返回 need_confirmation 时先问用户，不要自行选择。数字以 summary 为准，查明细不等于可以求和。",
        })
    if method == "tools/list":
        return _rpc(request_id, {"tools": _visible_tools(caller_payload, licensed_packages(state))})
    if method == "prompts/list":
        return _rpc(request_id, {"prompts": [_prompt_meta()]})
    if method == "prompts/get":
        name = (message.get("params") or {}).get("name")
        if name != "wealth-report":
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32602, "message": "没有这个说明"}}
        return _rpc(request_id, {"description": _prompt_meta()["description"], "messages": [
            {"role": "user", "content": {"type": "text", "text": _prompt_text()}},
        ]})
    if method == "tools/call":
        params = message.get("params") or {}
        name = params.get("name")
        arguments = params.get("arguments") or {}
        try:
            if state.settings.require_license:
                licensed_tables(state)
            if name == "list_catalog":
                text = _dump(_catalog_for_caller(state, session, caller_payload))
            elif name == "describe_table":
                text = _dump(_describe(state, session, arguments.get("table", "")))
            elif name == "search_catalog":
                text = _dump(_search_catalog(state, session, arguments))
            elif name == "describe_dataset":
                text = _dump(_describe_dataset(state, session, arguments.get("dataset", "")))
            elif name == "resolve_products":
                text = _dump(_resolve(state, session, arguments))
            elif name == "query_dataset":
                text = _dump(_query_dataset(state, session, caller_payload, arguments, export=False))
            elif name == "export_result":
                text = _dump(_query_dataset(state, session, caller_payload, arguments, export=True))
            elif name == "summarize_dataset":
                text = _dump(_summarize(state, session, caller_payload, arguments))
            elif name == "run_dashboard":
                text = _dump(_dashboard(state, session, caller_payload, arguments))
            elif name == "search_products":
                text = _dump(_search_products(state, session, arguments))
            elif name == "run_report":
                text = _dump(execute(state, session, caller_payload, arguments, actor_type="caller", preview=False))
            elif name in _METRIC_TOOLS:
                text = _dump(_query_metric(state, session, caller_payload, _METRIC_TOOLS[name], arguments))
            elif name == PORTFOLIO_TOOL_NAME:
                require_generic_query(caller_payload)
                if "customer" not in licensed_packages(state):
                    raise ServiceError("report_not_purchased", "爱玛持仓概况尚未接入", 403)
                try:
                    portfolio_request = PortfolioQuery.model_validate(arguments)
                except ValidationError as exc:
                    raise ServiceError("need_parameter", "请检查持仓概况的日期、场景或排除名单。") from exc
                text = _dump(query_portfolio(state.business, portfolio_request, licensed_tables(state)))
            elif name in _aima_tool_names():
                text = _dump(_query_aima(state, name, arguments))
            elif name == "resolve_channel_abbreviation":
                text = _dump(_resolve_channel(state, arguments))
            elif name == "export_status":
                text = _dump(_export_status(state, session, caller_payload, arguments.get("export_id", "")))
            else:
                return _rpc(request_id, {"content": [{"type": "text", "text": "未知工具"}], "isError": True})
        except ServiceError as exc:
            return _rpc(request_id, {"content": [{"type": "text", "text": json.dumps(exc.body(), ensure_ascii=False)}], "isError": True})
        return _rpc(request_id, {"content": [{"type": "text", "text": text}], "isError": False})
    if method == "ping":
        return _rpc(request_id, {})
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": "方法不存在"}}


def _rpc(request_id, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _prompt_meta() -> dict:
    return {"name": "wealth-report", "description": "理财报表的调用步骤。口径以工具返回的 summary 为准。"}


def _prompt_text() -> str:
    raw = (Path(__file__).resolve().parent / "skill.md").read_text(encoding="utf-8")
    if raw.startswith("---"):
        return raw.split("---", 2)[2].strip()
    return raw.strip()


_METRIC_TOOLS = {
    "query_latest_nav": "latest_nav",
    "query_nav_history": "nav_history",
    "query_disclosed_return": "disclosed_return",
    "query_nav_return": "nav_return",
}


def _tools() -> list[dict]:
    identifiers = {
        "product_ids": {"type": "array", "items": {"type": "string"}, "description": "产品 ID。一批放在同一次调用里。"},
        "sub_ids": {"type": "array", "items": {"type": "string"}, "description": "份额 ID。一批放在同一次调用里。"},
    }
    dates = {
        "start": {"type": "string", "description": "YYYY-MM-DD"},
        "end": {"type": "string", "description": "YYYY-MM-DD"},
    }
    dataset_query = {
        "type": "object",
        "properties": {
            "dataset": {"type": "string", "description": "数据集标识，来自 search_catalog 或 describe_dataset。"},
            "fields": {"type": "array", "items": {"type": "string"}, "description": "要返回的字段名。同一数据集多要一列时只改这里。"},
            "filters": {"type": "array", "items": {"type": "object"}, "description": "筛选。每项包含 field、op、value。op 可以是 eq、in、gte、lte、contains。"},
            "attach": {"type": "array", "items": {"type": "object"}, "description": "按已发布关联补列。每项包含 dataset 和 fields。一对多不会乘进主表。"},
            "start": {"type": "string", "description": "YYYY-MM-DD"},
            "end": {"type": "string", "description": "YYYY-MM-DD"},
            "as_of": {"type": "string", "description": "历史截止日 YYYY-MM-DD。有日期字段时，主查询只返回不晚于该日的记录。"},
            "sort": {"type": "array", "items": {"type": "object"}, "description": "排序。每项包含 field 和 direction。"},
            "page": {"type": "integer"},
            "page_size": {"type": "integer"},
            "product_codes": {"type": "array", "items": {"type": "string"}},
            "product_ids": {"type": "array", "items": {"type": "string"}},
            "sub_ids": {"type": "array", "items": {"type": "string"}},
            "sale_codes": {"type": "array", "items": {"type": "string"}},
            "fee_source": {"type": "string", "description": "1 是产品说明书上写的费率，2 是现在实际在收的费率。还没分开时返回 need_confirmation。"},
            "date_scope": {"type": "string", "description": "history 表示看全部历史，不收成某一天。"},
            "share_choice": {"type": "string", "description": "all 表示这几只子产品都要，每只单独列出。也可以传某一只子产品的编号。"},
            "include_test": {"type": "boolean", "description": "是否包含测试产品。默认不包含。"},
        },
        "required": ["dataset", "fields"],
    }
    return [
        {"name": "search_catalog", "description": "按中文业务词、别名、字段名或主题检索字段和数据集。只返回少量候选和差异说明，不要一次读取全部字段。", "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
        {"name": "describe_dataset", "description": "说明一张数据集的一行代表什么、业务主键、日期字段、单位、可用年份、可关联的数据集，以及允许的操作。", "inputSchema": {"type": "object", "properties": {"dataset": {"type": "string"}}, "required": ["dataset"]}},
        {"name": "resolve_products", "description": "把用户给的产品名称、销售代码或登记编码落到子产品。只有一只就直接用。有多只时标出歧义，让用户选，不要问按母产品汇总还是按子产品。", "inputSchema": {"type": "object", "properties": {
            "sale_codes": {"type": "array", "items": {"type": "string"}},
            "product_codes": {"type": "array", "items": {"type": "string"}},
            "product_ids": {"type": "array", "items": {"type": "string"}},
            "sub_ids": {"type": "array", "items": {"type": "string"}},
        }}},
        {"name": "query_dataset", "description": "按数据集和字段做只读明细查询，默认落到子产品。支持筛选、日期、排序和分页。可以只查一张数据集，也可以沿已发布关联补列。一对多明细单独返回，不会把金额放大。有多只子产品、没说看哪一天、或费率还没说清时返回 need_confirmation。不能求和或平均。", "inputSchema": dataset_query},
        {"name": "export_result", "description": "把同一次数据集查询的完整结果导出为 Excel 和 CSV。文件保留列类型、单位、实际日期和字典版本。", "inputSchema": dataset_query},
        {"name": "summarize_dataset", "description": "按字段已登记的聚合方式汇总。费率、占比和存续规模不能直接相加。跨期必须按日期分组。时点和份额口径与明细查询相同，缺参数时返回 need_confirmation。返回明细查询条件，便于回到完整明细。", "inputSchema": {"type": "object", "properties": {"dataset": {"type": "string"}, "measures": {"type": "array"}, "group_by": {"type": "array"}, "filters": {"type": "array"}, "start": {"type": "string"}, "end": {"type": "string"}, "as_of": {"type": "string"}, "fee_source": {"type": "string"}, "date_scope": {"type": "string"}, "share_choice": {"type": "string"}, "include_test": {"type": "boolean"}, "product_codes": {"type": "array"}, "product_ids": {"type": "array"}, "sub_ids": {"type": "array"}, "sale_codes": {"type": "array"}}, "required": ["dataset", "measures"]}},
        {"name": "run_dashboard", "description": "运行产品画像或候选对比。先落到子产品。一个产品底下有多只时返回 need_confirmation。as_of 是要看的那一天。本服务不读取客户持仓和流水。", "inputSchema": {"type": "object", "properties": {
            "dashboard": {"type": "string", "description": "product_profile 或 candidate_compare。"},
            "as_of": {"type": "string", "description": "要看的日期，YYYY-MM-DD。"},
            "product_codes": {"type": "array", "items": {"type": "string"}, "description": "产品登记编码。画像一个，对比至少两个。"},
            "sale_codes": {"type": "array", "items": {"type": "string"}, "description": "销售代码。用户选定子产品后传入。"},
            "sub_ids": {"type": "array", "items": {"type": "string"}, "description": "子产品编号。用户选定某一只后传入。"},
            "share_choice": {"type": "string", "description": "all 表示这几只子产品都要。"},
            "include_test": {"type": "boolean", "description": "是否包含测试产品。默认不包含。"},
        }, "required": ["dashboard"]}},
        {"name": "list_catalog", "description": "当前可查的数据集、表和指标。找字段请用 search_catalog，不要靠这份清单猜测中文含义。", "inputSchema": {"type": "object", "properties": {}}},
        {"name": "describe_table", "description": "查看一张表的字段、类型和中文说明。", "inputSchema": {"type": "object", "properties": {"table": {"type": "string"}}, "required": ["table"]}},
        {"name": "search_products", "description": "按销售代码查找子产品，可附加产品名称、风险等级、是否净值型。返回产品编号和子产品编号，不计算净值或收益率。", "inputSchema": {
            "type": "object",
            "properties": {
                "sale_codes": {"type": "array", "items": {"type": "string"}, "description": "销售代码，一次最多 500 个。"},
                "product_name": {"type": "string", "description": "产品名称，包含匹配。"},
                "internal_rating": {"type": "integer", "description": "内部评级：1 低风险，2 中低，3 中，4 中高，5 高。"},
                "is_net_worth_type": {"type": "integer", "description": "是否净值型：1 是，0 否。"},
            },
        }},
        {"name": "query_latest_nav", "description": "按产品 ID 或份额 ID 查询不晚于 as_of 的最新已披露净值。不传 as_of 时截止到今天。不要传销售代码。", "inputSchema": {"type": "object", "properties": {**identifiers, "as_of": {"type": "string", "description": "历史截止日 YYYY-MM-DD。只返回不晚于该日的披露净值。"}}}},
        {"name": "query_nav_history", "description": "按产品 ID 或份额 ID 查询一段日净值。结果大时只给预览和下载，不要用预览计算收益。", "inputSchema": {"type": "object", "properties": {**identifiers, **dates}}},
        {"name": "query_disclosed_return", "description": "按产品 ID 或份额 ID 读取库内披露的近一个月年化，不从净值重算。", "inputSchema": {"type": "object", "properties": {**identifiers, "as_of": {"type": "string", "description": "计算日 YYYY-MM-DD"}}}},
        {"name": "query_nav_return", "description": "按产品 ID 或份额 ID，用累计净值和期初单位净值计算区间收益。", "inputSchema": {"type": "object", "properties": {**identifiers, **dates}}},
        {"name": "export_status", "description": "查看某次导出是否可下载。", "inputSchema": {"type": "object", "properties": {"export_id": {"type": "string"}}, "required": ["export_id"]}},
        PORTFOLIO_TOOL,
        *_aima_schemas(),
    ]


def _catalog_for_caller(state: AppState, session: Session, caller: dict) -> dict:
    from .reports import report_catalog
    from .service import published
    catalog, revision, _head = published(session)
    reports = [
        item for item in report_catalog(licensed_packages(state), catalog)
        if item["status"] == "ready" and (not caller["allowed_reports"] or item["id"] in caller["allowed_reports"])
    ]
    from .datasets import build_datasets
    tables = [{
        "name": table.name, "role": table.role, "business_name": table.business_name, "grain": table.grain,
        "description": table.description, "storage_kind": table.storage_kind,
        "partition": table.partition.model_dump(mode="json") if table.partition else None,
    } for table in catalog.tables if table.storage_kind != "year_template"]
    datasets = [{
        "id": item["id"], "name": item["name"], "source_library": item["source_library"], "themes": item["themes"],
        "grain": item["grain"], "field_count": len(item["fields"]), "storage_kind": item["storage_kind"],
    } for item in build_datasets(catalog, licensed_tables(state))]
    return {"catalog_revision": revision, "customer": state.license.customer if state.license else "", "tables": tables, "datasets": datasets, "reports": reports,
            "rules": [{"id": rule.id, "name": rule.name, "summary": rule.summary} for rule in catalog.rules if rule.enabled]}


def _describe(state: AppState, session: Session, table_name: str) -> dict:
    from .service import published
    catalog, revision, _head = published(session)
    allowed = licensed_tables(state)
    if allowed is not None and table_name not in allowed:
        raise ServiceError("report_not_purchased", "这张表不在购买范围内", 403)
    table = next((item for item in catalog.tables if item.name == table_name), None)
    if table is None:
        raise ServiceError("report_unavailable", "字典中没有这张表", 404)
    return {"catalog_revision": revision, "table": table.model_dump(mode="json")}


def _search_products(state: AppState, session: Session, arguments: dict) -> dict:
    from .business import search_products
    from .service import published
    rating = arguments.get("internal_rating")
    net_type = arguments.get("is_net_worth_type")
    if rating is not None and rating not in {1, 2, 3, 4, 5}:
        raise ServiceError("need_parameter", "内部评级只能是 1 到 5", 422)
    if net_type is not None and net_type not in {0, 1}:
        raise ServiceError("need_parameter", "是否净值型只能是 0 或 1", 422)
    catalog, revision, _head = published(session)
    found = search_products(
        state.business, catalog,
        sale_codes=arguments.get("sale_codes") or [],
        product_name=str(arguments.get("product_name") or ""),
        internal_rating=rating,
        is_net_worth_type=net_type,
    )
    return {"catalog_revision": revision, **found}


def _query_metric(state: AppState, session: Session, caller: dict, report_id: str, arguments: dict) -> dict:
    from .service import execute
    if arguments.get("sale_codes") or arguments.get("product_codes"):
        raise ServiceError("need_parameter", "净值、收益率请传产品 ID 或份额 ID。销售代码先调用 search_products。", 422)
    payload = {
        "report_id": report_id,
        "product_ids": arguments.get("product_ids") or [],
        "sub_ids": arguments.get("sub_ids") or [],
        "start": arguments.get("start"),
        "end": arguments.get("end"),
        "as_of": arguments.get("as_of"),
    }
    return execute(state, session, caller, payload, actor_type="caller", preview=False)


def _resolve(state: AppState, session: Session, arguments: dict) -> dict:
    from .business import resolve_shares
    from .reports import ReportRequest, _scope_values
    from .service import published
    try:
        request = ReportRequest.model_validate({**arguments, "report_id": "latest_nav"})
    except ValidationError as exc:
        raise ServiceError("need_parameter", "产品解析参数无效，请用字符串数组传入产品编码或 ID", 422) from exc
    _scope_values(request)
    catalog, revision, _head = published(session)
    shares = resolve_shares(state.business, catalog, sale_codes=request.sale_codes, product_codes=request.product_codes, product_ids=request.product_ids, sub_ids=request.sub_ids)
    found_sales = {share["sale_code"] for share in shares}
    found = {share["product_code"] for share in shares}
    missing = [{"sale_code": code, "reason": "没有找到这只子产品"} for code in request.sale_codes if code not in found_sales]
    missing += [{"code": code, "reason": "没有找到这只子产品"} for code in request.product_codes if code not in found]
    return {"catalog_revision": revision, "shares": shares, "matches": _product_matches(arguments, shares), "missing": missing}


def _product_matches(arguments: dict, shares: list[dict]) -> list[dict]:
    specs = (
        ("sale_code", "sale_codes", "按销售代码找到了这只子产品", "这个销售代码对应好几只子产品"),
        ("product_code", "product_codes", "找到了唯一的一只子产品", "这个产品有好几只子产品"),
        ("product_id", "product_ids", "找到了唯一的一只子产品", "这个产品有好几只子产品"),
        ("sub_id", "sub_ids", "按子产品编号找到了", "这个编号对应了多条记录"),
    )
    matches = []
    for kind, key, single, multiple in specs:
        for raw in arguments.get(key) or []:
            code = raw.strip()
            hits = [share for share in shares if share.get(kind) == code]
            ambiguous = len(hits) > 1
            for hit in hits:
                matches.append({
                    "input": raw,
                    "input_kind": kind,
                    "matched_as": "sub_id" if kind == "sub_id" else "business_share",
                    "match_basis": multiple if ambiguous else single,
                    "ambiguous": ambiguous,
                    "parent_product": {"product_id": hit.get("product_id"), "product_code": hit.get("product_code")},
                    "business_share": {
                        "sub_id": hit.get("sub_id"),
                        "sale_code": hit.get("sale_code", ""),
                        "share_name": hit.get("share_name", ""),
                    },
                    "product_code": hit.get("product_code"),
                    "product_id": hit.get("product_id"),
                    "sub_id": hit.get("sub_id"),
                    "sale_code": hit.get("sale_code", ""),
                })
    return matches


def _search_catalog(state: AppState, session: Session, arguments: dict) -> dict:
    from .datasets import search_catalog
    from .service import published
    catalog, revision, _head = published(session)
    found = search_catalog(catalog, str(arguments.get("query") or ""), licensed_tables(state), packages=licensed_packages(state))
    return {"catalog_revision": revision, **found}


def _describe_dataset(state: AppState, session: Session, dataset_id: str) -> dict:
    from .datasets import describe_dataset
    from .service import published
    if not dataset_id:
        raise ServiceError("need_parameter", "请指定数据集", 422)
    catalog, revision, _head = published(session)
    found = describe_dataset(catalog, dataset_id, licensed_tables(state), packages=licensed_packages(state))
    if not found:
        raise ServiceError("report_not_purchased", "这张数据集不在已授权目录中", 403)
    return {"catalog_revision": revision, **found}


def _query_dataset(state: AppState, session: Session, caller: dict, arguments: dict, *, export: bool) -> dict:
    from .service import execute_dataset
    return execute_dataset(state, session, caller, arguments, actor_type="caller", export=export)


def _summarize(state: AppState, session: Session, caller: dict, arguments: dict) -> dict:
    from .analysis import summarize_dataset
    from .service import published, require_generic_query
    require_generic_query(caller)
    catalog, revision, _head = published(session)
    return summarize_dataset(state.business, catalog, arguments, licensed_tables(state), revision, licensed_packages(state))


def _dashboard(state: AppState, session: Session, caller: dict, arguments: dict) -> dict:
    from .analysis import run_dashboard
    from .service import export_weekly, published, require_generic_query
    require_generic_query(caller)
    export = arguments.get("export", False)
    if type(export) is not bool or (export and arguments.get("dashboard") != "aima_weekly"):
        raise ServiceError("need_parameter", "export 是爱玛周报使用的布尔参数", 422)
    catalog, revision, _head = published(session)
    result = run_dashboard(state.business, catalog, arguments, licensed_tables(state), revision, licensed_packages(state))
    return export_weekly(state, session, caller, arguments, result) if export else result


def _dump(payload) -> str:
    from .jsonutil import json_value
    return json.dumps(payload, ensure_ascii=False, default=json_value)


_GENERIC_TOOLS = {"query_dataset", "export_result", "summarize_dataset", "run_dashboard", PORTFOLIO_TOOL_NAME}


def _aima_schemas() -> list[dict]:
    from .aima_tools import tool_schemas
    return tool_schemas()


def _aima_tool_names() -> frozenset[str]:
    from .aima_tools import AIMA_TOOL_NAMES
    return AIMA_TOOL_NAMES


def _query_aima(state: AppState, name: str, arguments: dict) -> dict:
    from .aima_tools import TOOL_BY_NAME, query_aima_tool
    if state.settings.require_license and TOOL_BY_NAME[name]["table"] not in licensed_tables(state):
        raise ServiceError("report_not_purchased", "这张数据表不在客户授权范围内", 403)
    return query_aima_tool(state.business, name, arguments, licensed_packages(state))


def _resolve_channel(state: AppState, arguments: dict) -> dict:
    from .aima_tools import resolve_channel_abbreviation
    if state.settings.require_license and "lh_dc_wealth_org" not in licensed_tables(state):
        raise ServiceError("report_not_purchased", "机构维表不在客户授权范围内", 403)
    return resolve_channel_abbreviation(state.business, arguments)


def _visible_tools(caller: dict, packages: set[str] | None = None) -> list[dict]:
    tools = _tools()
    allowed = caller.get("allowed_reports") or []
    if allowed and "query_dataset" not in allowed:
        tools = [item for item in tools if item["name"] not in _GENERIC_TOOLS]
    if packages is not None and "customer" not in packages:
        hidden = _aima_tool_names() | {PORTFOLIO_TOOL_NAME}
        tools = [item for item in tools if item["name"] not in hidden]
    return tools


def _export_status(state: AppState, session: Session, caller: dict, export_id: str) -> dict:
    job = session.get(ExportJob, export_id)
    if job is None or job.caller_subject != caller["subject"]:
        raise ServiceError("not_found", "导出不存在", 404)
    if job.status != "ready":
        return {"id": job.id, "status": job.status, "error": job.error}
    from .security import sign_download
    expires = int(job.expires_at.replace(tzinfo=job.expires_at.tzinfo or timezone.utc).timestamp())
    token = sign_download(state.settings.download_secret, job.id, job.format, caller["revision"], expires)
    if caller["revision"] != job.caller_revision:
        raise ServiceError("unauthorized", "下载链接已失效", 401)
    return {
        "id": job.id,
        "status": "ready",
        "user_instruction": f"下载 {job.format.upper()}：{state.settings.public_base_url}/exports/{job.id}?token={token}",
    }
