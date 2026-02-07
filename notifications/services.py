from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.utils import timezone
import requests
import logging

from .models import Notification, NotificationType, NotificationChannel, UserNotificationPreference

logger = logging.getLogger(__name__)


class NotificationService:
    """Main service for sending notifications."""
    
    @classmethod
    def send(cls, user=None, notification_type=None, channels=None, 
             title='', message='', data=None, guest_email=None, guest_phone=None):
        """
        Send notification through specified channels.
        
        Args:
            user: User object (optional)
            notification_type: NotificationType enum
            channels: List of NotificationChannel (auto-detect if None)
            title: Notification title
            message: Notification message
            data: Extra data dict
            guest_email: Email for guest users
            guest_phone: Phone for guest users
        """
        if data is None:
            data = {}
            
        # Get user preferences
        if user and channels is None:
            channels = cls._get_user_channels(user, notification_type)
        elif channels is None:
            channels = [NotificationChannel.EMAIL]
        
        results = []
        
        for channel in channels:
            notification = Notification.objects.create(
                user=user,
                guest_email=guest_email,
                guest_phone=guest_phone,
                notification_type=notification_type,
                channel=channel,
                title=title,
                message=message,
                data=data,
            )
            
            try:
                if channel == NotificationChannel.EMAIL:
                    cls._send_email(notification)
                elif channel == NotificationChannel.SMS:
                    cls._send_sms(notification)
                elif channel == NotificationChannel.PUSH:
                    cls._send_push(notification)
                elif channel == NotificationChannel.IN_APP:
                    # In-app notifications are just stored
                    notification.is_sent = True
                    notification.sent_at = timezone.now()
                    notification.save()
                
                results.append({'channel': channel, 'success': True})
                
            except Exception as e:
                logger.error(f"Failed to send {channel} notification: {e}")
                notification.error_message = str(e)
                notification.save()
                results.append({'channel': channel, 'success': False, 'error': str(e)})
        
        return results

    @classmethod
    def _get_user_channels(cls, user, notification_type):
        """Get enabled channels based on user preferences."""
        channels = []
        
        try:
            prefs = user.notification_preferences
        except UserNotificationPreference.DoesNotExist:
            # Create default preferences
            prefs = UserNotificationPreference.objects.create(user=user)
        
        # Check notification type preference
        type_enabled = True
        if notification_type in [NotificationType.CART_REMINDER, NotificationType.CART_EXPIRING]:
            type_enabled = prefs.cart_reminders
        elif notification_type == NotificationType.PROMO:
            type_enabled = prefs.promotions
        elif notification_type == NotificationType.PRICE_DROP:
            type_enabled = prefs.price_alerts
        
        if not type_enabled:
            return [NotificationChannel.IN_APP]  # Always send in-app
        
        # Add enabled channels
        if prefs.email_enabled and user.email:
            channels.append(NotificationChannel.EMAIL)
        if prefs.sms_enabled and hasattr(user, 'phone') and user.phone:
            channels.append(NotificationChannel.SMS)
        if prefs.push_enabled:
            channels.append(NotificationChannel.PUSH)
        
        channels.append(NotificationChannel.IN_APP)
        
        return channels

    @classmethod
    def _send_email(cls, notification):
        """Send email notification."""
        recipient = notification.user.email if notification.user else notification.guest_email
        
        if not recipient:
            raise ValueError("No email recipient")
        
        # Render HTML template
        template_name = f"notifications/email/{notification.notification_type}.html"
        
        try:
            html_content = render_to_string(template_name, {
                'notification': notification,
                'user': notification.user,
                'data': notification.data,
            })
        except Exception:
            # Fallback to generic template
            html_content = render_to_string('notifications/email/generic.html', {
                'notification': notification,
                'user': notification.user,
                'data': notification.data,
            })
        
        text_content = strip_tags(html_content)
        
        email = EmailMultiAlternatives(
            subject=notification.title,
            body=text_content,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[recipient],
        )
        email.attach_alternative(html_content, "text/html")
        email.send()
        
        notification.is_sent = True
        notification.sent_at = timezone.now()
        notification.save()

    @classmethod
    def _send_sms(cls, notification):
        """Send SMS notification via Kavenegar."""
        recipient = notification.guest_phone
        if notification.user and hasattr(notification.user, 'phone'):
            recipient = notification.user.phone
        
        if not recipient:
            raise ValueError("No phone recipient")
        
        # Kavenegar API
        api_key = settings.KAVENEGAR_API_KEY
        url = f"https://api.kavenegar.com/v1/{api_key}/sms/send.json"
        
        response = requests.post(url, data={
            'receptor': recipient,
            'message': notification.message,
            'sender': settings.KAVENEGAR_SENDER,
        })
        
        if response.status_code != 200:
            raise Exception(f"SMS failed: {response.text}")
        
        notification.is_sent = True
        notification.sent_at = timezone.now()
        notification.save()

    @classmethod
    def _send_push(cls, notification):
        """Send push notification via Firebase."""
        if not notification.user:
            return
        
        # Get user's FCM tokens
        tokens = list(notification.user.fcm_tokens.values_list('token', flat=True))
        
        if not tokens:
            return
        
        # Firebase Cloud Messaging
        url = "https://fcm.googleapis.com/fcm/send"
        headers = {
            'Authorization': f'key={settings.FCM_SERVER_KEY}',
            'Content-Type': 'application/json',
        }
        
        payload = {
            'registration_ids': tokens,
            'notification': {
                'title': notification.title,
                'body': notification.message,
            },
            'data': notification.data,
        }
        
        response = requests.post(url, json=payload, headers=headers)
        
        if response.status_code != 200:
            raise Exception(f"Push failed: {response.text}")
        
        notification.is_sent = True
        notification.sent_at = timezone.now()
        notification.save()