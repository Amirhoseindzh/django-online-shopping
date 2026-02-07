import logging
from typing import Any

from django.db import transaction
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

logger = logging.getLogger(__name__)


@receiver(pre_save, sender="shop.Sold")
def store_original_status(sender: Any, instance: Any, **kwargs: Any) -> None:
    """Store original status before save for comparison."""
    if instance.pk:
        try:
            original = sender.objects.get(pk=instance.pk)
            instance._original_send_status = original.send_status
        except sender.DoesNotExist:
            instance._original_send_status = None
    else:
        instance._original_send_status = None


@receiver(post_save, sender="shop.Sold")
def order_status_changed(
    sender: Any, instance: Any, created: bool, **kwargs: Any
) -> None:
    """Trigger notifications when order is created or status changes."""
    from . import tasks

    order_id = instance.id

    def dispatch_confirmation():
        """Send order confirmation after transaction commits."""
        try:
            task = getattr(tasks, "send_order_confirmation")
            task.delay(order_id)
            logger.info(f"Dispatched confirmation task for order {order_id}")
        except Exception as e:
            logger.error(f"Failed to dispatch confirmation task: {e}")

    def dispatch_shipped(tracking_code):
        """Send shipped notification after transaction commits."""
        try:
            task = getattr(tasks, "send_order_shipped")
            task.delay(order_id, tracking_code)
            logger.info(f"Dispatched shipped task for order {order_id}")
        except Exception as e:
            logger.error(f"Failed to dispatch shipped task: {e}")

    def dispatch_delivered():
        """Send delivered notification after transaction commits."""
        try:
            task = getattr(tasks, "send_order_delivered")
            task.delay(order_id)
            logger.info(f"Dispatched delivered task for order {order_id}")
        except Exception as e:
            logger.error(f"Failed to dispatch delivered task: {e}")

    try:
        if created:
            logger.info(f"New order {order_id} created")
            transaction.on_commit(dispatch_confirmation)
        else:
            old_status = getattr(instance, "_original_send_status", None)
            new_status = instance.send_status

            if old_status is not None and old_status != new_status:
                logger.info(f"Order {order_id} status: {old_status} -> {new_status}")

                if new_status == "T":
                    tracking_code = getattr(instance, "tracking_code", None)
                    transaction.on_commit(lambda: dispatch_shipped(tracking_code))
                elif new_status == "D":
                    transaction.on_commit(dispatch_delivered)

    except Exception as e:
        logger.error(f"Error in order signal: {e}", exc_info=True)
