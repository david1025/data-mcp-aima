from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from .models import Base, CatalogHead, SiteState
from .settings import Settings

EMPTY_CATALOG = {"tables": [], "rules": [], "bindings": {}, "formulas": {}, "unauthorized_tables": []}


def make_engine(url: str):
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, pool_pre_ping=True)


def init_platform(settings: Settings) -> sessionmaker[Session]:
    engine = make_engine(settings.platform_url)
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as session:
        if session.get(CatalogHead, 1) is None:
            session.add(CatalogHead(id=1, draft_body=dict(EMPTY_CATALOG), published_body=None, published_revision=0))
        if session.get(SiteState, 1) is None:
            session.add(SiteState(
                id=1,
                download_ttl_seconds=settings.download_ttl_seconds,
                retention_days=7,
                share_limit=2000,
                display_note="",
                last_probe=None,
            ))
        session.commit()
    return factory


@contextmanager
def platform_session(factory: sessionmaker[Session]) -> Iterator[Session]:
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def site_state(session: Session) -> SiteState:
    state = session.get(SiteState, 1)
    if state is None:
        state = SiteState(id=1, download_ttl_seconds=1800, retention_days=7, share_limit=2000, display_note="")
        session.add(state)
    return state


def catalog_head(session: Session) -> CatalogHead:
    head = session.scalar(select(CatalogHead).where(CatalogHead.id == 1))
    if head is None:
        head = CatalogHead(id=1, draft_body=dict(EMPTY_CATALOG), published_body=None, published_revision=0)
        session.add(head)
    return head
