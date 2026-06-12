import asyncio
import logging
from datetime import datetime, timezone
from sqlalchemy import select, and_

from app.workers.celery_app import celery_app
from app.core.database import AsyncSessionLocal
from app.models.application import Application, ApplicationHistory
from app.fsm.machine import ApplicationStatus

logger = logging.getLogger(__name__)


async def _run_sla_check():
    now = datetime.now(timezone.utc)
    logger.info("Running SLA breach check at %s", now)
    
    async with AsyncSessionLocal() as db:
        # Fetch active applications where SLA has passed
        stmt = (
            select(Application)
            .where(
                and_(
                    Application.sla_due_at < now,
                    Application.status.notin_(
                        [ApplicationStatus.DRAFT, ApplicationStatus.APPROVED, ApplicationStatus.REJECTED]
                    )
                )
            )
        )
        results = await db.scalars(stmt)
        breached_apps = results.all()
        
        logger.info("Found %d applications breaching SLA.", len(breached_apps))
        
        for app in breached_apps:
            logger.warning(
                "SLA BREACHED: Application %s (Service: %s) submitted by User %s is past SLA due date %s.",
                app.id, app.service_name, app.user_id, app.sla_due_at
            )
            
            # Log to history
            history = ApplicationHistory(
                application_id=app.id,
                from_status=app.status,
                to_status=app.status,
                notes=f"SLA Breach detected! SLA was due at {app.sla_due_at.isoformat()}"
            )
            db.add(history)
            
        await db.commit()


@celery_app.task
def check_sla_breaches():
    """Celery task running the async SLA breach checking function."""
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
    loop.run_until_complete(_run_sla_check())
