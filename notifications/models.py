from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


class NotificationType(models.TextChoices):
    ORDER_CONFIRMED = 'order_confirmed', 'سفارش تأیید شد'
    ORDER_SHIPPED = 'order_shipped', 'سفارش ارسال شد'
    ORDER_DELIVERED = 'order_delivered', 'سفارش تحویل شد'
    CART_REMINDER = 'cart_reminder', 'یادآوری سبد خرید'
    CART_EXPIRING = 'cart_expiring', 'سبد خرید در حال انقضا'
    CART_EXPIRED = 'cart_expired', 'سبد خرید منقضی شد'
    PRICE_DROP = 'price_drop', 'کاهش قیمت'
    BACK_IN_STOCK = 'back_in_stock', 'موجود شد'
    PROMO = 'promo', 'تخفیف ویژه'


class NotificationChannel(models.TextChoices):
    EMAIL = 'email', 'ایمیل'
    SMS = 'sms', 'پیامک'
    PUSH = 'push', 'نوتیفیکیشن'
    IN_APP = 'in_app', 'درون برنامه'


class Notification(models.Model):
    """Store all notifications for tracking and history."""
    
    user = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        related_name='notifications',
        null=True, blank=True  # For guest notifications
    )
    guest_email = models.EmailField(blank=True, null=True)
    guest_phone = models.CharField(max_length=15, blank=True, null=True)
    
    notification_type = models.CharField(
        max_length=30, 
        choices=NotificationType.choices
    )
    channel = models.CharField(
        max_length=20, 
        choices=NotificationChannel.choices
    )
    
    title = models.CharField(max_length=255)
    message = models.TextField()
    data = models.JSONField(default=dict, blank=True)  # Extra data (order_id, etc.)
    
    is_sent = models.BooleanField(default=False)
    is_read = models.BooleanField(default=False)
    sent_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True, null=True)
    retry_count = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'is_read']),
            models.Index(fields=['notification_type', 'is_sent']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f"{self.notification_type} - {self.user or self.guest_email}"


class UserNotificationPreference(models.Model):
    """User preferences for notifications."""
    
    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        related_name='notification_preferences'
    )
    
    # Channel preferences
    email_enabled = models.BooleanField(default=True)
    sms_enabled = models.BooleanField(default=True)
    push_enabled = models.BooleanField(default=True)
    
    # Type preferences
    order_updates = models.BooleanField(default=True)
    cart_reminders = models.BooleanField(default=True)
    promotions = models.BooleanField(default=False)
    price_alerts = models.BooleanField(default=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Preferences for {self.user.username}"