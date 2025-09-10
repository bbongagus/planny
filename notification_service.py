import asyncio
import logging
from datetime import datetime
from telegram import Bot
from telegram.error import TelegramError
from data_models import NotificationManager, Event
from config import BOT_TOKEN

logger = logging.getLogger(__name__)


class NotificationService:
    """Service for handling event notifications"""

    def __init__(self, bot: Bot):
        self.bot = bot
        self.is_running = False

    async def send_event_reminder(self, event: Event) -> bool:
        """Send reminder for a specific event"""
        try:
            # Get all participants (confirmed + not confirmed)
            all_participants = event.confirmed + event.not_confirmed

            # Create reminder message
            message = (f"🔔 **Event Reminder**\n\n"
                       f"📅 **{event.title}** starts tomorrow!\n\n")

            if event.description and event.description.strip() and event.description != f"Событие: {event.title}":
                message += f"📝 {event.description}\n"

            if event.start_date:
                if event.end_date and event.start_date != event.end_date:
                    message += f"📅 Period: {event.start_date.strftime('%Y-%m-%d')} - {event.end_date.strftime('%Y-%m-%d')}\n"
                else:
                    message += f"📅 Date: {event.start_date.strftime('%Y-%m-%d')}\n"

            if event.location:
                message += f"📍 Location: {event.location}\n"

            if event.price:
                message += f"💰 Cost: {event.price} per person\n"

            confirmed_count = len(event.confirmed)
            not_confirmed_count = len(event.not_confirmed)
            total_count = confirmed_count + not_confirmed_count

            message += f"\n👥 Participants: {total_count}/{event.max_members}\n"
            message += f"✅ Confirmed: {confirmed_count}\n"
            message += f"⏸️ Pending: {not_confirmed_count}\n"

            if event.telegraph_url:
                message += f"\n🔗 Details: {event.telegraph_url}"

            # Send to chat
            await self.bot.send_message(chat_id=event.chat_id, text=message, parse_mode='Markdown')

            logger.info(f"Sent reminder for event {event.title} to chat {event.chat_id}")
            return True

        except TelegramError as e:
            logger.error(f"Failed to send reminder for event {event.title}: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending reminder for event {event.title}: {e}")
            return False

    async def check_and_send_reminders(self):
        """Check for events tomorrow and send reminders"""
        try:
            events_to_notify = NotificationManager.get_events_for_tomorrow()

            if not events_to_notify:
                logger.debug("No events to notify about")
                return

            logger.info(f"Found {len(events_to_notify)} events to notify about")

            for event in events_to_notify:
                success = await self.send_event_reminder(event)
                if success:
                    NotificationManager.mark_event_as_notified(event)
                    logger.info(f"Marked event {event.title} as notified")
                else:
                    logger.warning(f"Failed to send notification for event {event.title}")

                # Small delay between messages to avoid rate limiting
                await asyncio.sleep(1)

        except Exception as e:
            logger.error(f"Error in check_and_send_reminders: {e}")

    async def start_notification_loop(self):
        """Start the notification checking loop"""
        self.is_running = True
        logger.info("Starting notification service...")

        while self.is_running:
            try:
                current_time = datetime.now()

                # Check for notifications every hour, but only send at specific times
                # Send notifications at 9:00, 12:00, and 18:00
                if current_time.hour in [9, 12, 18] and current_time.minute < 5:
                    await self.check_and_send_reminders()

                # Wait 5 minutes before next check
                await asyncio.sleep(300)  # 5 minutes

            except Exception as e:
                logger.error(f"Error in notification loop: {e}")
                await asyncio.sleep(60)  # Wait 1 minute on error

    def stop(self):
        """Stop the notification service"""
        self.is_running = False
        logger.info("Notification service stopped")


# Global notification service instance
notification_service = None


def get_notification_service(bot: Bot = None) -> NotificationService:
    """Get or create notification service instance"""
    global notification_service
    if notification_service is None and bot:
        notification_service = NotificationService(bot)
    return notification_service
