"""Dedicated multi-tenant parallel IMAP IDLE / Fast-Polling Monitor daemon."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
import signal
import threading
import time

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.logging import configure_logging
from app.integrations.email.factory import build_adapter_for_account
from app.models import EmailAccount
from app.workers.tasks import run_account_sync

logger = logging.getLogger("maildesk.workers.imap_monitor")
_RUNNING = True


def _handle_stop(_signum, _frame):
    global _RUNNING
    _RUNNING = False


def _sync_single_account(account_id) -> None:
    """Run sync in an isolated DB session per account so multiple SaaS companies sync concurrently."""
    db = SessionLocal()
    try:
        account = db.query(EmailAccount).filter(EmailAccount.id == account_id).first()
        if not account or not account.is_active or account.connection_status == "disconnected":
            return
        result = run_account_sync(db, account)
        if result.get("newly_ingested", 0) > 0:
            logger.info(
                "Account %s auto-synced %d new messages (AI classified & ack checked)",
                account.email_address,
                result["newly_ingested"],
            )
    except Exception as exc:
        logger.warning("Account %s sync error: %s", account_id, exc)
    finally:
        db.close()


def stop_monitor_loop() -> None:
    global _RUNNING
    _RUNNING = False


def run_monitor_loop(register_signals: bool = True) -> None:
    global _RUNNING
    _RUNNING = True
    configure_logging()
    if register_signals and threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGINT, _handle_stop)
        signal.signal(signal.SIGTERM, _handle_stop)

    poll_interval = max(3, min(settings.EMAIL_POLL_INTERVAL_SECONDS, 60))
    logger.info("Starting multi-tenant parallel IMAP IDLE/polling service (poll_fallback=%ss)", poll_interval)
    backoff = 3

    while _RUNNING:
        db = SessionLocal()
        idle_target_id = None
        account_ids = []
        try:
            accounts = (
                db.query(EmailAccount)
                .filter(EmailAccount.is_active.is_(True), EmailAccount.connection_status != "disconnected")
                .all()
            )
            account_ids = [a.id for a in accounts]
            if len(accounts) == 1 and accounts[0].imap_idle_supported and accounts[0].connection_status == "connected":
                idle_target_id = accounts[0].id
        except Exception as exc:
            logger.error("Monitor query error: %s", exc)
            time.sleep(min(60, backoff))
            backoff *= 2
        finally:
            db.close()

        if account_ids and _RUNNING:
            with ThreadPoolExecutor(max_workers=min(10, len(account_ids))) as pool:
                futures = [pool.submit(_sync_single_account, aid) for aid in account_ids]
                for fut in as_completed(futures):
                    try:
                        fut.result()
                    except Exception as exc:
                        logger.warning("Worker thread error: %s", exc)
            backoff = 3

        # If a single IDLE-capable account is active, block on IMAP IDLE for instant push wakeup
        if _RUNNING and idle_target_id is not None:
            db_idle = SessionLocal()
            try:
                acc = db_idle.query(EmailAccount).filter(EmailAccount.id == idle_target_id).first()
                if acc:
                    adapter = build_adapter_for_account(acc)
                    if hasattr(adapter, "wait_for_new_mail_idle"):
                        adapter.wait_for_new_mail_idle(timeout_seconds=min(20, poll_interval * 3))
                        continue
            except Exception as exc:
                logger.debug("IMAP IDLE fallback to polling: %s", exc)
            finally:
                db_idle.close()

        for _ in range(poll_interval):
            if not _RUNNING:
                break
            time.sleep(1)

    logger.info("IMAP monitoring service stopped cleanly.")


if __name__ == "__main__":
    run_monitor_loop()
