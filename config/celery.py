from __future__ import absolute_import, unicode_literals

import os
from typing import Any

from celery import Celery
from celery.schedules import crontab

# Set default Django settings module
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

# Create Celery app
app = Celery("config")

# Load config from Django settings with CELERY_ prefix
app.config_from_object("django.conf:settings", namespace="CELERY")

# Auto-discover tasks in all installed apps
app.autodiscover_tasks()

# Configure Celery Beat Schedule and Timezone
# Using update() method to avoid type checker issues
beat_schedule: dict[str, Any] = {
    "check-pending-carts": {
        "task": "notifications.tasks.check_pending_carts",
        "schedule": crontab(minute="0", hour="*/2"),
    },
    "check-expiring-carts": {
        "task": "notifications.tasks.check_expiring_carts",
        "schedule": crontab(minute="30", hour="*"),
    },
    "cleanup-expired-carts": {
        "task": "notifications.tasks.cleanup_expired_carts",
        "schedule": crontab(minute="0", hour="3"),
    },
    "weekly-sales-report": {
        "task": "notifications.tasks.send_weekly_report",
        "schedule": crontab(minute="0", hour="9", day_of_week="1"),
    },
}

app.conf.update(
    timezone="Asia/Tehran",
    beat_schedule=beat_schedule,
)
