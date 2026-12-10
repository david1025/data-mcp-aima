"""后台和 MCP 共用的发布、取数和导出。"""

import hashlib
import json
import uuid
from datetime import timedelta, timezone
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from .business import business_engine, inspect_schema, probe
from .databases import assert_separate
from .catalog import (
    default_bindings, enabled_rules, include_in_published, inherit_templates, merge_inspection, parse_catalog,
    prepare_dictionary, publish_errors,
)
from .clock import today, utcnow
from .errors import ServiceError
from .exporting import write_csv, write_xlsx
from .license import LicenseDocument, LicenseError, load_license
from .models import AuditEvent, CallerToken, CatalogHead, ExportJob
from .reports import PREVIEW_LIMIT, ReportRequest, report_catalog, run_report
from .security import download_valid, new_token, sign_download, token_digest
from .settings import Settings, SettingsError
from . import db


class AppState:
    def __init__(self, settings: Settings):
        self.settings = settings
        assert_separate(settings.platform_url, settings.business_url)
        self.license_error = ""
        self.license: LicenseDocument | None = self._read_license()
        if settings.require_license and self.license is None:
            raise SettingsError(f"部署需要有效的客户许可。{self.license_error}")
        self.sessions = db.init_platform(settings)
        self.business: Engine = business_engine(
            settings.business_url,
            dialect_kind=settings.business_dialect,
            databases=settings.business_databases,
        )

    def _read_license(self) -> LicenseDocument | None:
        try:
            document = load_license(self.settings.license_file, self.settings.license_public_key, today=today())
        except (LicenseError, ValueError) as exc:
            self.license_error = str(exc) if isinstance(exc, LicenseError) else "许可公钥格式无效"
            return None
        self.license_error = ""
        return document

    def reload_license(self) -> None:
        self.license = self._read_license()


def audit(session: Session, actor_type: str, actor: str, action: str, outcome: str, detail: dict | None = None) -> None:
    session.add(AuditEvent(
        at=utcnow(), actor_type=actor_type, actor=actor, action=action, outcome=outcome, detail=detail or {}, request_note="",
    ))


def published(session: Session):
    head = db.catalog_head(session)
    if not head.published_body:
        raise ServiceError("report_unavailable", "字典尚未发布", 409)
    return parse_catalog(head.published_body), head.published_revision, head


def licensed_tables(state: AppState) -> set[str] | None:
    if state.settings.require_license and (state.license is None or state.license.expires_on < today()):
        raise ServiceError("license_unavailable", "客户数据许可不可用或已过期", 403)
    if state.license is None:
        return None
    return set(state.license.tables)


def licensed_packages(state: AppState) -> set[str]:
    from .license import PACKAGES
    if state.settings.require_license and (state.license is None or state.license.expires_on < today()):
        raise ServiceError("license_unavailable", "客户数据许可不可用或已过期", 403)
    if state.license is None:
        return set(PACKAGES)
    return set(state.license.packages)


def sync_draft(state: AppState, session: Session) -> dict:
    inspected, unauthorized = inspect_schema(state.business, licensed_tables(state))
    head = db.catalog_head(session)
    draft = parse_catalog(head.draft_body or {})
    merge_inspection(draft, inspected, unauthorized)
    default_bindings(draft)
    head.draft_body = draft.model_dump(mode="json")
    return head.draft_body


def publish_draft(state: AppState, session: Session) -> int:
    head = db.catalog_head(session)
    draft = parse_catalog(head.draft_body or {})
    inherit_templates(draft)
    head.draft_body = draft.model_dump(mode="json")
    published_catalog = draft
    if state.license is not None:
        allowed = set(state.license.tables)
        published_catalog = draft.model_copy(deep=True)
        published_catalog.tables = [table for table in draft.tables if include_in_published(table, allowed)]
    errors = publish_errors(published_catalog)
    if errors:
        raise ServiceError("report_unavailable", "；".join(errors), 422)
    head.published_revision += 1
    head.published_body = published_catalog.model_dump(mode="json")
    head.published_at = utcnow()
    return head.published_revision


def authenticate_caller(session: Session, raw_token: str) -> CallerToken:
    if not raw_token:
        raise ServiceError("unauthorized", "需要调用令牌", 401)
    caller = session.scalar(select(CallerToken).where(CallerToken.token_sha256 == token_digest(raw_token)))
    now = utcnow()
    expires = caller.expires_at if caller is not None else None
    if expires is not None and expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if caller is None or not caller.enabled or (expires is not None and expires <= now):
        raise ServiceError("unauthorized", "调用令牌无效", 401)
    caller.last_used_at = now
    return caller


def purge_exports(state: AppState, session: Session) -> int:
    site = db.site_state(session)
    cutoff = utcnow() - timedelta(days=site.retention_days)
    jobs = session.scalars(select(ExportJob).where(ExportJob.created_at < cutoff)).all()
    root = state.settings.export_dir.resolve()
    removed = 0
    for job in jobs:
        if job.path:
            path = Path(job.path).resolve()
            if root in path.parents and path.is_file():
                path.unlink()
        session.delete(job)
        removed += 1
    return removed


def execute(state: AppState, session: Session, caller: dict, payload: dict, *, actor_type: str, preview: bool) -> dict:
    purge_exports(state, session)
    try:
        request = ReportRequest.model_validate(payload)
    except ValidationError as exc:
        raise ServiceError("need_parameter", "报表参数无效", 422) from exc
    catalog, revision, _head = published(session)
    site = db.site_state(session)
    try:
        result, rows, notes = run_report(
            state.business, catalog, revision, licensed_packages(state), request,
            caller, share_limit=site.share_limit, preview=preview,
        )
    except ServiceError as exc:
        audit(session, actor_type, caller["subject"], "report.preview" if preview else "mcp.run_report", "error",
              {"report_id": request.report_id, "code": exc.code, "catalog_revision": revision})
        session.commit()
        raise
    except SQLAlchemyError as exc:
        audit(session, actor_type, caller["subject"], "report.preview" if preview else "mcp.run_report", "error",
              {"report_id": request.report_id, "code": "query_failed", "catalog_revision": revision})
        session.commit()
        message = "理财库里没有已发布字典指向的表" if "doesn't exist" in str(exc).lower() or "no such table" in str(exc).lower() else "理财库查询失败"
        raise ServiceError("report_unavailable", message, 502) from exc
    if result["delivery"] == "file" and not preview:
        result = _store_files(state, session, caller, request, revision, result, rows, notes, site.download_ttl_seconds)
    audit(session, actor_type, caller["subject"], "report.preview" if preview else "mcp.run_report", "ok", {
        "report_id": request.report_id,
        "catalog_revision": revision,
        "row_count": result["row_count"],
        "rules": result["rules"],
        "scope_count": len(request.sale_codes) + len(request.product_codes) + len(request.product_ids) + len(request.sub_ids),
        "delivery": result["delivery"],
    })
    return result


def require_generic_query(caller: dict) -> None:
    """查询、导出、汇总和看板共用同一条令牌范围。只授权快捷报表时不能读通用数据。"""
    allowed = caller.get("allowed_reports") or []
    if allowed and "query_dataset" not in allowed:
        raise ServiceError("report_not_purchased", "当前令牌不能查询该范围的数据", 403)


def _digest(caller: dict, request: ReportRequest, revision: int, rows: list, related_sheets: list | None = None) -> str:
    from .jsonutil import json_value
    body = {
        "subject": caller["subject"],
        "revision": caller["revision"],
        "report": request.report_id,
        "params": request.model_dump(mode="json"),
        "catalog": revision,
        "rows": rows,
        "related_sheets": related_sheets or [],
    }
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True, default=json_value).encode()).hexdigest()


def _store_files(state: AppState, session: Session, caller: dict, request: ReportRequest, revision: int, result: dict, rows: list, notes: list, ttl: int) -> dict:
    digest = _digest(caller, request, revision, rows, result.get("related_sheets"))
    now = utcnow()
    existing = session.scalars(select(ExportJob).where(
        ExportJob.params_digest == digest, ExportJob.status == "ready", ExportJob.caller_revision == caller["revision"],
    )).all()
    fresh = [job for job in existing if job.expires_at and job.expires_at.replace(tzinfo=job.expires_at.tzinfo or now.tzinfo) > now and job.path and Path(job.path).is_file()]
    if len({job.format for job in fresh}) >= 1 and any(job.format == "csv" for job in fresh):
        jobs = fresh
    else:
        jobs = []
        folder = state.settings.export_dir
        columns = result["columns"]
        for fmt in ("csv", "xlsx"):
            job_id = str(uuid.uuid4())
            path = folder / f"{job_id}.{fmt}"
            job = ExportJob(
                id=job_id, caller_subject=caller["subject"], caller_revision=caller["revision"], report_id=request.report_id,
                format=fmt, status="building", row_count=len(rows), params_digest=digest, catalog_revision=revision,
                created_at=now, expires_at=now + timedelta(seconds=ttl),
            )
            try:
                extra_sheets = result.get("related_sheets") or None
                if fmt == "csv":
                    write_csv(path, columns, rows, notes, extra_sheets)
                else:
                    write_xlsx(path, columns, rows, notes, extra_sheets, main_sheet=result.get("main_sheet"))
                job.status = "ready"
                job.path = str(path)
                job.size_bytes = path.stat().st_size
            except (ValueError, OSError) as exc:
                job.status = "failed"
                job.error = str(exc)[:200]
                if path.exists():
                    path.unlink()
            session.add(job)
            jobs.append(job)
    formats = []
    for job in jobs:
        if job.status != "ready":
            formats.append({"format": job.format, "status": job.status, "error": job.error})
            continue
        expires = int(job.expires_at.replace(tzinfo=job.expires_at.tzinfo or timezone.utc).timestamp())
        token = sign_download(state.settings.download_secret, job.id, job.format, caller["revision"], expires)
        formats.append({
            "format": job.format,
            "status": "ready",
            "download_url": f"{state.settings.public_base_url}/exports/{job.id}?token={token}",
            "expires_at": job.expires_at.isoformat(),
            "size_bytes": job.size_bytes,
        })
    ready = [item for item in formats if item["status"] == "ready"]
    if result.get("truncated"):
        instruction = f"结果超过 {result.get('row_count', 0)} 行的已交付部分，不是全量。请缩小筛选后重新导出。"
    elif ready:
        minutes = max(1, ttl // 60)
        instruction = "文件与本次查询是同一份全量结果，预览只显示前若干行。链接 {} 分钟内有效。".format(minutes) + " ".join(
            f"{item['format'].upper()}：{item['download_url']}" for item in ready
        )
    else:
        instruction = "导出没有完成。"
    result["rows"] = rows[:PREVIEW_LIMIT]
    for sheet in result.get("related_sheets") or []:
        sheet["rows"] = sheet.get("rows", [])[:PREVIEW_LIMIT]
    result["delivery"] = "file"
    result["export"] = {"status": "ready" if ready else "failed", "formats": formats}
    result["user_instruction"] = instruction
    return result


class DatasetExportRequest(BaseModel):
    report_id: str
    payload: dict


def export_weekly(state: AppState, session: Session, caller: dict, payload: dict, result: dict) -> dict:
    from .formulas import as_date

    numeric_columns = {
        "持有本金", "认购日净值", "持有份额", "期末净值", "持有收益", "现金管理收益", "披露七日年化",
        "近7日年化", "近30日年化", "近90日年化", "近365日年化", "周度本金差额", "到期到账",
        "本期本金", "上期本金", "差额", "截至本周持有收益", "截至上周持有收益", "本周收益", "本周到账",
        "本金占比", "平均持有收益率", "有收益数据的本金",
    }
    date_columns = {"认购日", "期末净值日", "到期日"}
    result["main_sheet"] = "持仓理财明细"
    for sheet in [result, *result["related_sheets"]]:
        if sheet.get("name") == "到期统计":
            sheet["name"] = "到期理财统计"
        for row in sheet["rows"]:
            for index, column in enumerate(sheet["columns"]):
                if row[index] in (None, ""):
                    continue
                if column in numeric_columns:
                    row[index] = Decimal(str(row[index]))
                elif column in date_columns:
                    row[index] = as_date(row[index]) or row[index]
    revision = result["catalog_revision"]
    request = DatasetExportRequest(report_id="aima_weekly", payload=payload)
    notes = [
        ("报告日", result["as_of"]), ("上一期报告日", result["previous_as_of"] or ""),
        ("持仓批次", str(payload["batch_id"])), ("目录修订", str(revision)), ("周报口径", result["summary"]),
    ]
    for item in result["missing"]:
        notes.append((f"持仓 {item['holding_id']}", item["reason"]))
    for item in result["missing_income"]:
        periods = "、".join(label for field, label in (("current", "本期"), ("previous", "上期")) if item[field])
        notes.append((f"持仓 {item['holding_id']}", f"{periods}缺少收益数据"))
    purge_exports(state, session)
    result = _store_files(state, session, caller, request, revision, result, result["rows"], notes,
                          db.site_state(session).download_ttl_seconds)
    audit(session, "caller", caller["subject"], "mcp.export_aima_weekly", result["export"]["status"],
          {"catalog_revision": revision, "row_count": result["row_count"]})
    return result


def execute_dataset(state: AppState, session: Session, caller: dict, payload: dict, *, actor_type: str, export: bool) -> dict:
    purge_exports(state, session)
    require_generic_query(caller)
    catalog, revision, _head = published(session)
    from .query import run_dataset_query
    try:
        result = run_dataset_query(
            state.business, catalog, payload, licensed_tables(state), revision, export=export,
            packages=licensed_packages(state),
        )
    except ServiceError as exc:
        audit(session, actor_type, caller["subject"], "mcp.query_dataset", "error",
              {"dataset": payload.get("dataset"), "code": exc.code, "catalog_revision": revision})
        session.commit()
        raise
    except SQLAlchemyError as exc:
        audit(session, actor_type, caller["subject"], "mcp.query_dataset", "error",
              {"dataset": payload.get("dataset"), "code": "query_failed", "catalog_revision": revision})
        session.commit()
        message = "理财库里没有已发布字典指向的表" if "no such table" in str(exc).lower() or "doesn't exist" in str(exc).lower() else "理财库查询失败"
        raise ServiceError("report_unavailable", message, 502) from exc
    notes = result.pop("notes", [])
    rows = result["rows"]
    if export:
        request = DatasetExportRequest(report_id=f"dataset:{result['dataset']}"[:64], payload=payload)
        result = _store_files(state, session, caller, request, revision, result, rows, notes, db.site_state(session).download_ttl_seconds)
    audit(session, actor_type, caller["subject"], "mcp.export_result" if export else "mcp.query_dataset", "ok", {
        "dataset": result.get("dataset"),
        "catalog_revision": revision,
        "row_count": result["row_count"],
        "delivery": result["delivery"],
    })
    return result


def open_export(state: AppState, session: Session, export_id: str, token: str) -> tuple[Path, str, str]:
    job = session.get(ExportJob, export_id)
    if job is None or job.status != "ready" or not job.path:
        raise ServiceError("not_found", "导出文件不存在", 404)
    caller = session.get(CallerToken, job.caller_subject)
    now = utcnow()
    if caller is None or not caller.enabled or caller.revision != job.caller_revision:
        raise ServiceError("unauthorized", "下载链接已失效", 401)
    if not download_valid(state.settings.download_secret, token, job.id, job.format, caller.revision, int(now.timestamp())):
        raise ServiceError("unauthorized", "下载链接无效或已过期", 401)
    path = Path(job.path).resolve()
    root = state.settings.export_dir.resolve()
    if root not in path.parents:
        raise ServiceError("not_found", "导出文件不存在", 404)
    media = "text/csv" if job.format == "csv" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return path, media, f"{job.report_id}.{job.format}"


def overview(state: AppState, session: Session) -> dict:
    purge_exports(state, session)
    now = utcnow()
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    calls = session.scalar(select(func.count()).select_from(AuditEvent).where(AuditEvent.action == "mcp.run_report", AuditEvent.at >= start)) or 0
    failures = session.scalar(select(func.count()).select_from(AuditEvent).where(AuditEvent.action == "mcp.run_report", AuditEvent.outcome == "error", AuditEvent.at >= start)) or 0
    exports = session.scalar(select(func.count()).select_from(ExportJob).where(ExportJob.created_at >= start)) or 0
    enabled = session.scalar(select(func.count()).select_from(CallerToken).where(CallerToken.enabled.is_(True))) or 0
    head = db.catalog_head(session)
    site = db.site_state(session)
    alerts = []
    if state.license is not None and (state.license.expires_on - today()).days <= 30:
        alerts.append({"level": "warning", "message": f"许可将于 {state.license.expires_on.isoformat()} 到期"})
    probe_state = site.last_probe or {}
    if probe_state and not probe_state.get("ok"):
        alerts.append({"level": "error", "message": "业务库最近一次探测失败"})
    soon = now + timedelta(days=7)
    expiring = session.scalars(select(CallerToken).where(CallerToken.enabled.is_(True), CallerToken.expires_at.is_not(None), CallerToken.expires_at <= soon)).all()
    if expiring:
        alerts.append({"level": "warning", "message": f"{len(expiring)} 把调用令牌将在 7 日内到期"})
    catalog = parse_catalog(head.published_body) if head.published_body else parse_catalog(head.draft_body or {})
    if head.published_body:
        from .catalog import partition_problems
        for problem in partition_problems(catalog.tables):
            alerts.append({"level": "error", "message": problem})
        formula = catalog.formulas.get("max_drawdown")
        if "nav" in licensed_packages(state) and (formula is None or formula.status != "published"):
            alerts.append({"level": "warning", "message": "最大回撤公式尚未发布"})
    packages = licensed_packages(state)
    recent = session.scalars(select(AuditEvent).where(AuditEvent.action == "mcp.run_report").order_by(AuditEvent.id.desc()).limit(8)).all()
    return {
        "tokens_enabled": enabled,
        "calls_today": calls,
        "failures_today": failures,
        "exports_today": exports,
        "catalog_revision": head.published_revision,
        "alerts": alerts,
        "recent_calls": [_audit_view(item) for item in recent],
        "reports": report_catalog(packages, catalog) if head.published_body else [],
        "source": source_view(state, site),
    }


def _connection_view(url: str, access: str, last_probe=None) -> dict:
    from sqlalchemy.engine.url import make_url
    parsed = make_url(url)
    query = parsed.query if isinstance(parsed.query, dict) else dict(parsed.query)
    return {
        "dialect": parsed.drivername,
        "host": parsed.host,
        "database": parsed.database,
        "username": parsed.username,
        "tls": bool(query.get("ssl_ca") or query.get("ssl")),
        "access": access,
        "last_probe": last_probe,
    }


def source_view(state: AppState, site) -> dict:
    from .sources import database_roles
    business = _connection_view(state.settings.business_url, "read_only", site.last_probe)
    if state.settings.business_dialect == "doris":
        selected = set(state.settings.business_databases)
        business["engine"] = "doris"
        business["databases"] = [item for item in database_roles() if item["name"] in selected]
    return {
        "platform": _connection_view(state.settings.platform_url, "read_write"),
        "business": business,
    }


def run_probe(state: AppState, session: Session) -> dict:
    started = utcnow()
    try:
        probe(state.business)
    except Exception as exc:
        result = {"ok": False, "error": type(exc).__name__, "at": started.isoformat(), "latency_ms": int((utcnow() - started).total_seconds() * 1000)}
    else:
        result = {"ok": True, "at": started.isoformat(), "latency_ms": int((utcnow() - started).total_seconds() * 1000)}
    db.site_state(session).last_probe = result
    return result


def issue_token(session: Session, *, display_name: str, department: str, expires_at, allowed_reports: list[str]) -> tuple[CallerToken, str]:
    raw = new_token()
    caller = CallerToken(
        subject="tok_" + token_digest(raw)[:20],
        display_name=display_name,
        department=department,
        enabled=True,
        expires_at=expires_at,
        token_sha256=token_digest(raw),
        allowed_reports=allowed_reports,
        revision=1,
        created_at=utcnow(),
    )
    session.add(caller)
    return caller, raw


def caller_view(caller: CallerToken) -> dict:
    return {
        "subject": caller.subject,
        "display_name": caller.display_name,
        "department": caller.department,
        "enabled": caller.enabled,
        "expires_at": caller.expires_at.isoformat() if caller.expires_at else None,
        "allowed_reports": caller.allowed_reports or [],
        "revision": caller.revision,
        "last_used_at": caller.last_used_at.isoformat() if caller.last_used_at else None,
        "created_at": caller.created_at.isoformat() if caller.created_at else None,
    }


def _audit_view(item: AuditEvent) -> dict:
    return {
        "id": item.id,
        "at": item.at.isoformat() if item.at else None,
        "actor_type": item.actor_type,
        "actor": item.actor,
        "action": item.action,
        "outcome": item.outcome,
        "detail": item.detail,
    }


def import_dictionary(state: AppState, session: Session, payload: bytes, filename: str, *, apply: bool) -> dict:
    head = db.catalog_head(session)
    draft = parse_catalog(head.draft_body or {})
    try:
        diff, updated = prepare_dictionary(draft, payload, filename, licensed_tables(state))
    except ValueError as exc:
        raise ServiceError("invalid_file", str(exc), 422) from exc
    if apply:
        head.draft_body = updated.model_dump(mode="json")
    changes = diff["changes"]
    diff = {**diff, "changes": changes[:30], "change_count": len(changes)}
    return diff


def session_factory(state: AppState) -> sessionmaker[Session]:
    return state.sessions


def rules_for_response(catalog) -> list[dict]:
    return enabled_rules(catalog)
