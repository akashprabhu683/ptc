"""FastAPI application entrypoint for Industrial AI MailDesk."""

from contextlib import asynccontextmanager
import threading

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api import (
    ai,
    analytics,
    auth,
    automation,
    categories,
    customers,
    email_accounts,
    emails,
    employees,
    health,
    quotations,
    replies,
    settings as settings_router,
)
from app.core.config import settings
from app.core.database import Base, engine
from app.core.logging import configure_logging
from app.core.rate_limit import limiter
import app.models  # noqa: F401 - register all ORM metadata


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging("DEBUG" if settings.DEBUG else "INFO")
    # Ensure tables & new columns exist when running in local SQLite dev mode
    if settings.DATABASE_URL.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
        with engine.begin() as conn:
            cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(product_catalog)").fetchall()}
            if "availability_status" not in cols:
                conn.exec_driver_sql("ALTER TABLE product_catalog ADD COLUMN availability_status VARCHAR(32) NOT NULL DEFAULT 'in_stock'")
            if "stock_quantity" not in cols:
                conn.exec_driver_sql("ALTER TABLE product_catalog ADD COLUMN stock_quantity INTEGER")
            if "lead_time" not in cols:
                conn.exec_driver_sql("ALTER TABLE product_catalog ADD COLUMN lead_time VARCHAR(128)")

    monitor_thread = None
    if settings.ENABLE_IN_PROCESS_IMAP_MONITOR:
        from app.workers.imap_monitor import run_monitor_loop, stop_monitor_loop

        monitor_thread = threading.Thread(
            target=run_monitor_loop,
            kwargs={"register_signals": False},
            daemon=True,
            name="in-process-imap-monitor",
        )
        monitor_thread.start()

    yield

    if monitor_thread is not None:
        from app.workers.imap_monitor import stop_monitor_loop

        stop_monitor_loop()


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="AI-Powered Industrial Email Management & Automation Platform",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

prefix = settings.API_PREFIX
app.include_router(health.router, prefix=prefix)
app.include_router(auth.router, prefix=prefix)
app.include_router(email_accounts.router, prefix=prefix)
app.include_router(emails.router, prefix=prefix)
app.include_router(ai.router, prefix=prefix)
app.include_router(replies.router, prefix=prefix)
app.include_router(automation.router, prefix=prefix)
app.include_router(categories.router, prefix=prefix)
app.include_router(customers.router, prefix=prefix)
app.include_router(employees.router, prefix=prefix)
app.include_router(quotations.router, prefix=prefix)
app.include_router(analytics.router, prefix=prefix)
app.include_router(settings_router.router, prefix=prefix)
