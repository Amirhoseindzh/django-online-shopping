import json
import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone
from django_redis import get_redis_connection

logger = logging.getLogger(__name__)


# ==================== ORDER NOTIFICATIONS ====================


@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    name="notifications.tasks.send_order_confirmation",
)
def send_order_confirmation(self, order_id):
    """Send order confirmation notification."""
    from django.contrib.auth import get_user_model
    from shop.models import Sold

    from .models import NotificationType
    from .services import NotificationService

    User = get_user_model()
    logger.info(f"Sending order confirmation for order {order_id}")

    try:
        order = Sold.objects.select_related("user").get(id=order_id)

        NotificationService.send(
            user=order.user,
            notification_type=NotificationType.ORDER_CONFIRMED,
            title="سفارش شما ثبت شد",
            message=f"سفارش شما با کد پیگیری {order.follow_up_code} با موفقیت ثبت شد.",
            data={
                "order_id": order.pk,
                "follow_up_code": order.follow_up_code,
                "total": str(order.grand_total),
            },
        )

        logger.info(f"Order confirmation sent for order {order_id}")
        return f"Confirmation sent for order {order_id}"

    except Sold.DoesNotExist:
        logger.error(f"Order {order_id} not found")
        return f"Order {order_id} not found"
    except Exception as e:
        logger.error(f"Failed to send order confirmation: {e}")
        raise self.retry(exc=e)


@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    name="notifications.tasks.send_order_shipped",
)
def send_order_shipped(self, order_id, tracking_code=None):
    """Send order shipped notification."""
    from shop.models import Sold

    from .models import NotificationType
    from .services import NotificationService

    logger.info(f"Sending shipped notification for order {order_id}")

    try:
        order = Sold.objects.select_related("user").get(id=order_id)

        message = f"سفارش شما با کد پیگیری {order.follow_up_code} ارسال شد."
        if tracking_code:
            message += f" کد رهگیری مرسوله: {tracking_code}"

        NotificationService.send(
            user=order.user,
            notification_type=NotificationType.ORDER_SHIPPED,
            title="سفارش شما ارسال شد",
            message=message,
            data={
                "order_id": order.pk,
                "follow_up_code": order.follow_up_code,
                "tracking_code": tracking_code,
            },
        )

        return f"Shipped notification sent for order {order_id}"

    except Exception as e:
        logger.error(f"Failed to send shipped notification: {e}")
        raise self.retry(exc=e)


@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    name="notifications.tasks.send_order_delivered",
)
def send_order_delivered(self, order_id):
    """Send order delivered notification."""
    from shop.models import Sold

    from .models import NotificationType
    from .services import NotificationService

    logger.info(f"Sending delivered notification for order {order_id}")

    try:
        order = Sold.objects.select_related("user").get(id=order_id)

        NotificationService.send(
            user=order.user,
            notification_type=NotificationType.ORDER_DELIVERED,
            title="سفارش شما تحویل داده شد",
            message=f"سفارش شما با کد پیگیری {order.follow_up_code} تحویل داده شد. از خرید شما متشکریم!",
            data={
                "order_id": order.pk,
                "follow_up_code": order.follow_up_code,
            },
        )

        return f"Delivered notification sent for order {order_id}"

    except Exception as e:
        logger.error(f"Failed to send delivered notification: {e}")
        raise self.retry(exc=e)


# ==================== CART NOTIFICATIONS ====================


@shared_task(bind=True, name="notifications.tasks.check_pending_carts")
def check_pending_carts(self):
    """Check for carts with items pending for more than 24 hours."""
    logger.info("Starting check_pending_carts task")

    try:
        redis = get_redis_connection("cart")
        cart_keys = redis.keys("cart:user_*")

        logger.info(f"Found {len(cart_keys)} cart keys")

        processed = 0
        for key in cart_keys:
            key_str = key.decode() if isinstance(key, bytes) else key

            try:
                user_id = int(key_str.split("_")[1])
            except (IndexError, ValueError):
                logger.warning(f"Invalid cart key format: {key_str}")
                continue

            cart_data = redis.hgetall(key)
            if not cart_data:
                continue

            # Check if reminder already sent (stored in same Redis DB)
            reminder_key = f"cart_reminder_sent:{user_id}"
            if redis.exists(reminder_key):
                continue

            # Calculate cart age from TTL
            ttl = redis.ttl(key)
            if ttl <= 0:
                continue

            # Assuming 30 day TTL, calculate age
            max_ttl = 30 * 24 * 60 * 60
            cart_age_seconds = max_ttl - ttl
            cart_age_hours = cart_age_seconds / 3600

            # Send reminder if cart is older than 24 hours
            if cart_age_hours >= 24:
                send_cart_reminder.delay(user_id, key_str)
                # Set flag to prevent sending again for 48 hours
                redis.setex(reminder_key, 48 * 60 * 60, "1")
                processed += 1
                logger.info(f"Scheduled reminder for user {user_id}")

        logger.info(f"Checked {len(cart_keys)} carts, scheduled {processed} reminders")
        return f"Checked {len(cart_keys)} carts, scheduled {processed} reminders"

    except Exception as e:
        logger.error(f"Error in check_pending_carts: {e}", exc_info=True)
        raise


@shared_task(bind=True, name="notifications.tasks.check_expiring_carts")
def check_expiring_carts(self):
    """Check for carts that will expire soon (within 3 days)."""
    logger.info("Starting check_expiring_carts task")

    try:
        redis = get_redis_connection("cart")
        cart_keys = redis.keys("cart:user_*")
        expiring_soon_threshold = 3 * 24 * 60 * 60  # 3 days in seconds

        expiring_count = 0

        for key in cart_keys:
            key_str = key.decode() if isinstance(key, bytes) else key

            try:
                user_id = int(key_str.split("_")[1])
            except (IndexError, ValueError):
                continue

            ttl = redis.ttl(key)

            # If TTL is less than 3 days and more than 0
            if 0 < ttl < expiring_soon_threshold:
                expiring_key = f"cart_expiring_sent:{user_id}"
                if redis.exists(expiring_key):
                    continue

                days_left = max(1, ttl // (24 * 60 * 60))
                send_cart_expiring.delay(user_id, key_str, days_left)

                # Set flag for 24 hours
                redis.setex(expiring_key, 24 * 60 * 60, "1")
                expiring_count += 1
                logger.info(
                    f"Scheduled expiring notification for user {user_id}, {days_left} days left"
                )

        logger.info(f"Checked {len(cart_keys)} carts, {expiring_count} expiring soon")
        return f"Checked {len(cart_keys)} carts, {expiring_count} expiring soon"

    except Exception as e:
        logger.error(f"Error in check_expiring_carts: {e}", exc_info=True)
        raise


@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    name="notifications.tasks.send_cart_reminder",
)
def send_cart_reminder(self, user_id, cart_key):
    """Send reminder for abandoned cart."""
    from django.contrib.auth import get_user_model

    from .models import NotificationType
    from .services import NotificationService

    User = get_user_model()
    logger.info(f"Sending cart reminder to user {user_id}")

    try:
        user = User.objects.get(id=user_id)
        redis = get_redis_connection("cart")

        cart_data = redis.hgetall(cart_key)
        if not cart_data:
            logger.warning(f"Cart {cart_key} is empty, skipping")
            return "Cart is empty"

        items = []
        total = 0
        for field, value in cart_data.items():
            try:
                item = json.loads(value)
                items.append(item)
                total += float(item.get("finally_price", 0))
            except (json.JSONDecodeError, TypeError):
                continue

        if not items:
            return "No valid items in cart"

        item_count = len(items)
        first_item = items[0]

        NotificationService.send(
            user=user,
            notification_type=NotificationType.CART_REMINDER,
            title="سبد خرید شما منتظر شماست!",
            message=f"شما {item_count} کالا به ارزش {total:,.0f} تومان در سبد خرید دارید. همین الان خرید خود را تکمیل کنید!",
            data={
                "item_count": item_count,
                "total": total,
                "first_item_name": first_item.get("product_name", ""),
                "first_item_image": first_item.get("product_image", ""),
            },
        )

        logger.info(f"Cart reminder sent to user {user_id}")
        return f"Reminder sent to user {user_id}"

    except User.DoesNotExist:
        logger.warning(f"User {user_id} not found for cart reminder")
        return f"User {user_id} not found"
    except Exception as e:
        logger.error(
            f"Failed to send cart reminder to user {user_id}: {e}", exc_info=True
        )
        raise self.retry(exc=e)


@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    name="notifications.tasks.send_cart_expiring",
)
def send_cart_expiring(self, user_id, cart_key, days_left):
    """Send notification that cart is about to expire."""
    from django.contrib.auth import get_user_model

    from .models import NotificationType
    from .services import NotificationService

    User = get_user_model()
    logger.info(f"Sending cart expiring notification to user {user_id}")

    try:
        user = User.objects.get(id=user_id)
        redis = get_redis_connection("cart")

        cart_data = redis.hgetall(cart_key)
        if not cart_data:
            return "Cart is empty"

        item_count = len(cart_data)

        NotificationService.send(
            user=user,
            notification_type=NotificationType.CART_EXPIRING,
            title="سبد خرید شما در حال انقضاست!",
            message=f"سبد خرید شما با {item_count} کالا تا {days_left} روز دیگر منقضی می‌شود. قبل از انقضا خرید خود را تکمیل کنید.",
            data={
                "item_count": item_count,
                "days_left": days_left,
            },
        )

        logger.info(f"Cart expiring notification sent to user {user_id}")
        return f"Expiring notification sent to user {user_id}"

    except User.DoesNotExist:
        logger.warning(f"User {user_id} not found")
        return f"User {user_id} not found"
    except Exception as e:
        logger.error(f"Failed to send cart expiring notification: {e}", exc_info=True)
        raise self.retry(exc=e)


@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    name="notifications.tasks.send_cart_expired",
)
def send_cart_expired(self, user_id, items_data):
    """Send notification that cart has expired."""
    from django.contrib.auth import get_user_model

    from .models import NotificationType
    from .services import NotificationService

    User = get_user_model()
    logger.info(f"Sending cart expired notification to user {user_id}")

    try:
        user = User.objects.get(id=user_id)

        items = json.loads(items_data) if isinstance(items_data, str) else items_data
        item_count = len(items)

        NotificationService.send(
            user=user,
            notification_type=NotificationType.CART_EXPIRED,
            title="سبد خرید شما منقضی شد",
            message=f"متأسفانه سبد خرید شما با {item_count} کالا منقضی شد. می‌توانید دوباره محصولات مورد علاقه خود را به سبد اضافه کنید.",
            data={
                "item_count": item_count,
                "items": items[:3],
            },
        )

        return f"Expired notification sent to user {user_id}"

    except User.DoesNotExist:
        logger.warning(f"User {user_id} not found")
        return f"User {user_id} not found"
    except Exception as e:
        logger.error(f"Failed to send cart expired notification: {e}", exc_info=True)
        raise self.retry(exc=e)


@shared_task(bind=True, name="notifications.tasks.cleanup_expired_carts")
def cleanup_expired_carts(self):
    """Cleanup task for maintenance."""
    logger.info("Starting cleanup_expired_carts task")

    try:
        redis = get_redis_connection("cart")

        reminder_keys = redis.keys("cart_reminder_sent:*")
        expiring_keys = redis.keys("cart_expiring_sent:*")

        logger.info(
            f"Cart cleanup completed. "
            f"Active reminder flags: {len(reminder_keys)}, "
            f"Expiring flags: {len(expiring_keys)}"
        )

        return f"Cleanup completed. Flags: {len(reminder_keys)} reminders, {len(expiring_keys)} expiring"

    except Exception as e:
        logger.error(f"Error in cleanup_expired_carts: {e}", exc_info=True)
        raise


# ==================== UTILITY TASKS ====================


@shared_task(bind=True, name="notifications.tasks.send_weekly_report")
def send_weekly_report(self):
    """Send weekly sales report to admins."""
    from django.contrib.auth import get_user_model
    from shop.models import Sold

    from .models import NotificationChannel, NotificationType
    from .services import NotificationService

    User = get_user_model()
    logger.info("Generating weekly sales report")

    try:
        week_ago = timezone.now() - timedelta(days=7)

        orders = Sold.objects.filter(created_at__gte=week_ago)
        total_sales = sum(o.grand_total for o in orders)
        order_count = orders.count()

        admins = User.objects.filter(is_staff=True, email__isnull=False)

        for admin in admins:
            NotificationService.send(
                user=admin,
                notification_type=NotificationType.PROMO,
                channels=[NotificationChannel.EMAIL],
                title="گزارش هفتگی فروش",
                message=f"تعداد سفارشات: {order_count}\nمجموع فروش: {total_sales:,} تومان",
                data={
                    "order_count": order_count,
                    "total_sales": str(total_sales),
                    "period": "weekly",
                },
            )

        logger.info(f"Weekly report sent to {admins.count()} admins")
        return f"Weekly report sent to {admins.count()} admins"

    except Exception as e:
        logger.error(f"Failed to send weekly report: {e}", exc_info=True)
        raise
