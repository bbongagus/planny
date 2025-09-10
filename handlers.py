import logging
import re
from datetime import datetime, date
from typing import Optional, Tuple
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler
from data_models import Event, User
from telegraph_manager import TelegraphManager

logger = logging.getLogger(__name__)

# States for ConversationHandler
WAITING_EVENT_NAME, WAITING_DATE, WAITING_PRICE, WAITING_LOCATION, WAITING_MEMBERS, WAITING_DESCRIPTION, WAITING_DATES = range(
    7
)


def parse_date(date_str: str) -> Optional[date]:
    """Parse date string in various formats"""
    date_str = date_str.strip()

    # Common date formats
    formats = [
        '%Y-%m-%d',  # 2025-01-15
        '%d.%m.%Y',  # 15.01.2025
        '%d/%m/%Y',  # 15/01/2025
        '%d-%m-%Y',  # 15-01-2025
        '%Y.%m.%d',  # 2025.01.15
        '%Y/%m/%d',  # 2025/01/15
        '%d.%m.%y',  # 15.01.25
        '%d/%m/%y',  # 15/01/25
        '%d-%m-%y',  # 15-01-25
    ]

    for fmt in formats:
        try:
            parsed_date = datetime.strptime(date_str, fmt).date()
            return parsed_date
        except ValueError:
            continue

    return None


def parse_date_with_time(date_str: str) -> Tuple[Optional[date], str]:
    """Parse date string and return both parsed date and original string"""
    # Try to extract just the date part for parsing
    date_part = date_str

    # Look for date patterns
    date_patterns = [
        r'\d{4}-\d{1,2}-\d{1,2}',  # 2025-01-15
        r'\d{1,2}\.\d{1,2}\.\d{4}',  # 15.01.2025
        r'\d{1,2}/\d{1,2}/\d{4}',  # 15/01/2025
        r'\d{1,2}-\d{1,2}-\d{4}',  # 15-01-2025
        r'\d{4}\.\d{1,2}\.\d{1,2}',  # 2025.01.15
        r'\d{4}/\d{1,2}/\d{1,2}',  # 2025/01/15
    ]

    for pattern in date_patterns:
        match = re.search(pattern, date_str)
        if match:
            date_part = match.group()
            break

    parsed_date = parse_date(date_part)
    return parsed_date, date_str


# Initialize Telegraph manager
telegraph = TelegraphManager()


class EventHandlers:
    """Event command handlers"""

    @staticmethod
    async def create_event(update: Update, context: ContextTypes.DEFAULT_TYPE) -> Optional[int]:
        """Create event command"""
        user = update.effective_user

        # Save user
        display_name = user.full_name or user.username or f"User {user.id}"
        user_obj = User(
            user_id=user.id,
            username=user.username or '',
            first_name=user.first_name or '',
            last_name=user.last_name or '',
            display_name=display_name
        )
        user_obj.save()

        if context.args:
            # If name passed as argument
            title = ' '.join(context.args).strip()
            return await EventHandlers._create_event_with_title(update, title, user)
        else:
            # Initiate dialog
            await update.message.reply_text("🎉 Creating new event\n\n"
                                            "Enter event name:")
            return WAITING_EVENT_NAME

    @staticmethod
    async def handle_event_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """Handle event name in dialog"""
        title = update.message.text.strip()
        user = update.effective_user

        await EventHandlers._create_event_with_title(update, title, user)
        return ConversationHandler.END

    @staticmethod
    async def _create_event_with_title(update: Update, title: str, user) -> None:
        """Create event with specified name"""
        if len(title) > 256:
            await update.message.reply_text("❌ Name too long. Maximum 256 characters.")
            return

        # Create event
        creator_name = user.full_name or user.username or f"User {user.id}"
        chat_id = update.effective_chat.id
        event = Event(title=title, creator_id=user.id, creator_name=creator_name, chat_id=chat_id)

        # Create Telegraph page
        telegraph_result = telegraph.create_page(event)
        if telegraph_result:
            event.telegraph_path = telegraph_result['path']
            event.telegraph_url = telegraph_result['url']

        # Save event and set as current
        event.save()
        event.set_current_for_user(user.id, chat_id)

        # Update main page
        telegraph.update_main_page_for_chat(chat_id)

        # Send link
        if event.telegraph_url:
            await update.message.reply_text(f"🔗 {event.telegraph_url}")
        else:
            await update.message.reply_text(f"✅ Event '{title}' created!")

    @staticmethod
    async def set_description(update: Update, context: ContextTypes.DEFAULT_TYPE) -> Optional[int]:
        """Set event description command"""
        user_id = update.effective_user.id

        if context.args:
            # If description passed as argument
            description = ' '.join(context.args).strip()
            return await EventHandlers._set_event_description(update, user_id, description)
        else:
            # Initiate dialog
            await update.message.reply_text("📝 Enter event description:")
            return WAITING_DESCRIPTION

    @staticmethod
    async def handle_description(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """Handle description in dialog"""
        description = update.message.text.strip()
        user_id = update.effective_user.id

        await EventHandlers._set_event_description(update, user_id, description)
        return ConversationHandler.END

    @staticmethod
    async def _set_event_description(update: Update, user_id: int, description: str) -> None:
        """Set event description"""
        chat_id = update.effective_chat.id
        event = Event.get_current_for_user(user_id, chat_id)
        if not event:
            await update.message.reply_text("❌ No active event for editing.")
            return

        event.description = description
        event.save()
        telegraph.update_page(event)
        telegraph.update_main_page_for_chat(chat_id)

        await update.message.reply_text("✅ Done")

    @staticmethod
    async def set_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> Optional[int]:
        """Set event date command"""
        user_id = update.effective_user.id

        if context.args:
            # If date passed as argument
            date_str = ' '.join(context.args).strip()
            return await EventHandlers._set_event_date(update, user_id, date_str)
        else:
            # Initiate dialog
            await update.message.reply_text("📅 Enter event date and time:")
            return WAITING_DATE

    @staticmethod
    async def handle_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """Handle date in dialog"""
        date_str = update.message.text.strip()
        user_id = update.effective_user.id

        await EventHandlers._set_event_date(update, user_id, date_str)
        return ConversationHandler.END

    @staticmethod
    async def _set_event_date(update: Update, user_id: int, date_str: str) -> None:
        """Set event date"""
        chat_id = update.effective_chat.id
        event = Event.get_current_for_user(user_id, chat_id)
        if not event:
            await update.message.reply_text("❌ No active event for editing.")
            return

        # Parse date and keep original string
        parsed_date, original_str = parse_date_with_time(date_str)

        if parsed_date:
            event.start_date = parsed_date
            event.date = original_str  # Keep original string for display
            event.save()
            telegraph.update_page(event)
            telegraph.update_main_page_for_chat(chat_id)

            await update.message.reply_text(
                f"✅ Date set to: {original_str} (parsed as {parsed_date.strftime('%Y-%m-%d')})"
            )
        else:
            await update.message.reply_text(
                f"❌ Could not parse date '{date_str}'. Please use formats like:\n"
                "• 2025-01-15\n"
                "• 15.01.2025\n"
                "• 15/01/2025\n"
                "• January 15 18:00\n"
                "• 15.01.2025 18:00"
            )

    @staticmethod
    async def set_price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> Optional[int]:
        """Set event price command"""
        user_id = update.effective_user.id

        if context.args:
            # If price passed as argument
            try:
                price = float(context.args[0])
                return await EventHandlers._set_event_price(update, user_id, price)
            except ValueError:
                await update.message.reply_text("❌ Invalid price format.")
                return
        else:
            # Initiate dialog
            await update.message.reply_text("💰 Enter participation price:")
            return WAITING_PRICE

    @staticmethod
    async def handle_price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """Handle price in dialog"""
        try:
            price = float(update.message.text.strip())
            user_id = update.effective_user.id
            await EventHandlers._set_event_price(update, user_id, price)
        except ValueError:
            await update.message.reply_text("❌ Invalid price format.")

        return ConversationHandler.END

    @staticmethod
    async def _set_event_price(update: Update, user_id: int, price: float) -> None:
        """Set event price"""
        chat_id = update.effective_chat.id
        event = Event.get_current_for_user(user_id, chat_id)
        if not event:
            await update.message.reply_text("❌ No active event for editing.")
            return

        event.price = price
        event.save()
        telegraph.update_page(event)
        telegraph.update_main_page_for_chat(chat_id)

        await update.message.reply_text("✅ Done")

    @staticmethod
    async def set_location(update: Update, context: ContextTypes.DEFAULT_TYPE) -> Optional[int]:
        """Set event location command"""
        user_id = update.effective_user.id

        if context.args:
            # If location passed as argument
            location = ' '.join(context.args).strip()
            return await EventHandlers._set_event_location(update, user_id, location)
        else:
            # Initiate dialog
            await update.message.reply_text("📍 Enter event location:")
            return WAITING_LOCATION

    @staticmethod
    async def handle_location(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """Handle location in dialog"""
        location = update.message.text.strip()
        user_id = update.effective_user.id

        await EventHandlers._set_event_location(update, user_id, location)
        return ConversationHandler.END

    @staticmethod
    async def _set_event_location(update: Update, user_id: int, location: str) -> None:
        """Set event location"""
        chat_id = update.effective_chat.id
        event = Event.get_current_for_user(user_id, chat_id)
        if not event:
            await update.message.reply_text("❌ No active event for editing.")
            return

        event.location = location
        event.save()
        telegraph.update_page(event)
        telegraph.update_main_page_for_chat(chat_id)

        await update.message.reply_text("✅ Done")

    @staticmethod
    async def set_members_count(update: Update, context: ContextTypes.DEFAULT_TYPE) -> Optional[int]:
        """Set participant limit command"""
        user_id = update.effective_user.id

        if context.args:
            # If count passed as argument
            try:
                max_members = int(context.args[0])
                if max_members < 1 or max_members > 1000:
                    raise ValueError
                return await EventHandlers._set_event_members(update, user_id, max_members)
            except ValueError:
                await update.message.reply_text("❌ Invalid participant count (1-1000).")
                return
        else:
            # Initiate dialog
            await update.message.reply_text("👥 Enter maximum number of participants:")
            return WAITING_MEMBERS

    @staticmethod
    async def handle_members(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """Handle member count in dialog"""
        try:
            max_members = int(update.message.text.strip())
            if max_members < 1 or max_members > 1000:
                raise ValueError
            user_id = update.effective_user.id
            await EventHandlers._set_event_members(update, user_id, max_members)
        except ValueError:
            await update.message.reply_text("❌ Invalid participant count (1-1000).")

        return ConversationHandler.END

    @staticmethod
    async def _set_event_members(update: Update, user_id: int, max_members: int) -> None:
        """Set event participant limit"""
        chat_id = update.effective_chat.id
        event = Event.get_current_for_user(user_id, chat_id)
        if not event:
            await update.message.reply_text("❌ No active event for editing.")
            return

        event.max_members = max_members
        event.save()
        telegraph.update_page(event)
        telegraph.update_main_page_for_chat(chat_id)

        await update.message.reply_text("✅ Done")

    @staticmethod
    async def delete_event(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Delete last created event command"""
        user_id = update.effective_user.id
        chat_id = update.effective_chat.id
        user_events = Event.get_user_events(user_id, chat_id)

        if not user_events:
            await update.message.reply_text("❌ You have no created events.")
            return

        # Get the last created event
        last_event = user_events[-1]

        # Create confirmation keyboard
        keyboard = [
            [InlineKeyboardButton("✅ Yes, delete", callback_data=f"delete_final:{last_event.id}")],
            [InlineKeyboardButton("❌ Cancel", callback_data="cancel_delete")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        confirmed_count = len(last_event.confirmed)
        not_confirmed_count = len(last_event.not_confirmed)
        total_count = confirmed_count + not_confirmed_count

        await update.message.reply_text(
            f"🗑️ Are you sure you want to delete the event?\n\n"
            f"📝 {last_event.title}\n"
            f"👥 Participants: {total_count}\n"
            f"📅 Date: {last_event.date or 'not set'}\n\n"
            f"⚠️ This action cannot be undone!",
            reply_markup=reply_markup
        )

    @staticmethod
    async def attend(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Join event command"""
        chat_id = update.effective_chat.id
        events = Event.get_chat_events(chat_id)
        if not events:
            await update.message.reply_text("📋 No available events.")
            return

        keyboard = []
        for event in events:
            confirmed_count = len(event.confirmed)
            not_confirmed_count = len(event.not_confirmed)
            total_count = confirmed_count + not_confirmed_count

            title = f"{event.title} ({total_count}/{event.max_members})"
            keyboard.append([InlineKeyboardButton(title, callback_data=f"attend:{event.id}")])

        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("📋 Choose event to join:", reply_markup=reply_markup)

    @staticmethod
    async def confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Confirm participation command"""
        user_id = update.effective_user.id
        chat_id = update.effective_chat.id
        events = Event.get_chat_events(chat_id)

        # Find events where user is in not_confirmed list
        user_events = []
        for event in events:
            if user_id in event.not_confirmed:
                user_events.append(event)

        if not user_events:
            await update.message.reply_text("📋 No events to confirm participation.")
            return

        keyboard = []
        for event in user_events:
            keyboard.append([InlineKeyboardButton(event.title, callback_data=f"confirm:{event.id}")])

        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("📋 Choose event to confirm:", reply_markup=reply_markup)

    @staticmethod
    async def attend_confirmed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Join event with confirmation command"""
        chat_id = update.effective_chat.id
        events = Event.get_chat_events(chat_id)
        if not events:
            await update.message.reply_text("📋 No available events.")
            return

        keyboard = []
        for event in events:
            confirmed_count = len(event.confirmed)
            not_confirmed_count = len(event.not_confirmed)
            total_count = confirmed_count + not_confirmed_count

            title = f"{event.title} ({total_count}/{event.max_members})"
            keyboard.append([InlineKeyboardButton(title, callback_data=f"attend_confirmed:{event.id}")])

        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("📋 Choose event to join:", reply_markup=reply_markup)

    @staticmethod
    async def get_events(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Show all events command"""
        chat_id = update.effective_chat.id
        events = Event.get_chat_events(chat_id)
        if not events:
            await update.message.reply_text("📋 No created events.")
            return

        keyboard = []
        for event in events:
            confirmed_count = len(event.confirmed)
            not_confirmed_count = len(event.not_confirmed)
            total_count = confirmed_count + not_confirmed_count

            title = f"{event.title} ({total_count}/{event.max_members})"
            keyboard.append([InlineKeyboardButton(title, callback_data=f"open_event:{event.id}")])

        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("📋 All events:", reply_markup=reply_markup)

    @staticmethod
    async def my_events(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Show user's events command"""
        user_id = update.effective_user.id
        chat_id = update.effective_chat.id
        user_events = Event.get_user_events(user_id, chat_id)

        if not user_events:
            await update.message.reply_text("📋 You have no created events.")
            return

        keyboard = []
        for event in user_events:
            confirmed_count = len(event.confirmed)
            not_confirmed_count = len(event.not_confirmed)
            total_count = confirmed_count + not_confirmed_count

            title = f"{event.title} ({total_count}/{event.max_members})"
            keyboard.append([InlineKeyboardButton(title, callback_data=f"open_event:{event.id}")])

        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("📋 Your events:", reply_markup=reply_markup)

    @staticmethod
    async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Show navigation menu command"""
        keyboard = [
            [InlineKeyboardButton("🎉 Create Event", callback_data="create_event")],
            [InlineKeyboardButton("📋 All Events", callback_data="get_events")],
            [InlineKeyboardButton("👤 My Events", callback_data="my_events")],
            [InlineKeyboardButton("👥 Join Event", callback_data="attend")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("📋 Main Menu:", reply_markup=reply_markup)

    @staticmethod
    async def set_dates(update: Update, context: ContextTypes.DEFAULT_TYPE) -> Optional[int]:
        """Set event start and end dates command"""
        user_id = update.effective_user.id

        if context.args and len(context.args) >= 2:
            # If both dates passed as arguments
            start_date_str = context.args[0]
            end_date_str = context.args[1]
            return await EventHandlers._set_event_dates(update, user_id, start_date_str, end_date_str)
        else:
            # Initiate dialog
            await update.message.reply_text(
                "📅 Enter start and end dates separated by space:\n"
                "Example: 2025-01-15 2025-01-20\n"
                "Supported formats: YYYY-MM-DD, DD.MM.YYYY, DD/MM/YYYY"
            )
            return WAITING_DATES

    @staticmethod
    async def handle_dates(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """Handle dates in dialog"""
        dates_str = update.message.text.strip()
        user_id = update.effective_user.id

        # Split by space and take first two parts
        parts = dates_str.split()
        if len(parts) >= 2:
            start_date_str = parts[0]
            end_date_str = parts[1]
            await EventHandlers._set_event_dates(update, user_id, start_date_str, end_date_str)
        else:
            await update.message.reply_text(
                "❌ Please provide both start and end dates separated by space.\n"
                "Example: 2025-01-15 2025-01-20"
            )

        return ConversationHandler.END

    @staticmethod
    async def _set_event_dates(update: Update, user_id: int, start_date_str: str, end_date_str: str) -> None:
        """Set event start and end dates"""
        chat_id = update.effective_chat.id
        event = Event.get_current_for_user(user_id, chat_id)
        if not event:
            await update.message.reply_text("❌ No active event for editing.")
            return

        # Parse both dates
        start_date = parse_date(start_date_str)
        end_date = parse_date(end_date_str)

        if not start_date:
            await update.message.reply_text(f"❌ Could not parse start date '{start_date_str}'")
            return

        if not end_date:
            await update.message.reply_text(f"❌ Could not parse end date '{end_date_str}'")
            return

        if start_date > end_date:
            await update.message.reply_text("❌ Start date cannot be after end date")
            return

        # Set dates
        event.start_date = start_date
        event.end_date = end_date

        # Update display date to show range
        if start_date == end_date:
            event.date = start_date.strftime('%Y-%m-%d')
        else:
            event.date = f"{start_date.strftime('%Y-%m-%d')} - {end_date.strftime('%Y-%m-%d')}"

        event.save()
        telegraph.update_page(event)
        telegraph.update_main_page_for_chat(chat_id)

        await update.message.reply_text(
            f"✅ Dates set:\n"
            f"Start: {start_date.strftime('%Y-%m-%d')}\n"
            f"End: {end_date.strftime('%Y-%m-%d')}"
        )

    @staticmethod
    async def main_page(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Get or create main page with all events"""
        chat_id = update.effective_chat.id
        events = Event.get_chat_events(chat_id)

        # Get or create main page
        telegraph_result = telegraph.get_or_create_main_page(chat_id, events)

        if telegraph_result and telegraph_result.get('url'):
            if events:
                await update.message.reply_text(
                    f"📋 **Main Page**\n\n"
                    f"🔗 {telegraph_result['url']}\n\n"
                    f"This page contains links to all {len(events)} events in this chat.\n"
                    f"The page automatically updates when events are added or modified."
                )
            else:
                await update.message.reply_text(
                    f"📋 **Main Page**\n\n"
                    f"🔗 {telegraph_result['url']}\n\n"
                    f"No events available yet. The page will update automatically when events are created."
                )
        else:
            await update.message.reply_text("❌ Could not create main page.")

    @staticmethod
    async def check_notifications(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Manual check for notifications (admin command)"""
        from notification_service import get_notification_service
        from data_models import NotificationManager

        user_id = update.effective_user.id
        chat_id = update.effective_chat.id

        # Simple admin check - only creator of events can trigger this
        user_events = Event.get_user_events(user_id, chat_id)
        if not user_events:
            await update.message.reply_text("❌ Only event creators can check notifications.")
            return

        # Get events for tomorrow
        events_tomorrow = NotificationManager.get_events_for_tomorrow()
        chat_events = [e for e in events_tomorrow if e.chat_id == chat_id]

        if not chat_events:
            await update.message.reply_text("📋 No events scheduled for tomorrow in this chat.")
            return

        # Send notification for each event
        bot = context.bot
        notification_service = get_notification_service(bot)
        if not notification_service:
            await update.message.reply_text("❌ Notification service not available.")
            return

        sent_count = 0
        for event in chat_events:
            success = await notification_service.send_event_reminder(event)
            if success:
                NotificationManager.mark_event_as_notified(event)
                sent_count += 1

        await update.message.reply_text(f"✅ Sent {sent_count} notification(s) for tomorrow's events.")


class CallbackHandlers:
    """Callback query handlers"""

    @staticmethod
    async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Main callback query handler"""
        query = update.callback_query
        await query.answer()

        data_parts = query.data.split(':')
        action = data_parts[0]

        if action == "attend":
            await CallbackHandlers._handle_attend(query, data_parts[1])
        elif action == "confirm":
            await CallbackHandlers._handle_confirm(query, data_parts[1])
        elif action == "attend_confirmed":
            await CallbackHandlers._handle_attend_confirmed(query, data_parts[1])
        elif action == "open_event":
            await CallbackHandlers._handle_open_event(query, data_parts[1])
        elif action == "set_current":
            await CallbackHandlers._handle_set_current(query, data_parts[1])
        elif action == "delete_confirm":
            await CallbackHandlers._handle_delete_confirm(query, data_parts[1])
        elif action == "delete_final":
            await CallbackHandlers._handle_delete_final(query, data_parts[1])
        elif action == "create_event":
            await query.edit_message_text("Use /create_event command to create a new event")
        elif action == "get_events":
            await query.edit_message_text("Use /get_events command to see all events")
        elif action == "my_events":
            await query.edit_message_text("Use /my_events command to see your events")

    @staticmethod
    async def _handle_attend(query, event_id: str) -> None:
        """Handle event participation"""
        user_id = query.from_user.id
        event = Event.get(event_id)

        if not event:
            await query.edit_message_text("❌ Event not found.")
            return

        if event.add_member(user_id, confirmed=False):
            telegraph.update_page(event)
            telegraph.update_main_page_for_chat(event.chat_id)
            await query.edit_message_text(
                f"✅ You have been added to the participants list of event '{event.title}'!\n"
                "Don't forget to confirm your participation."
            )
        else:
            await query.edit_message_text("❌ Could not join the event.")

    @staticmethod
    async def _handle_confirm(query, event_id: str) -> None:
        """Handle participation confirmation"""
        user_id = query.from_user.id
        event = Event.get(event_id)

        if not event:
            await query.edit_message_text("❌ Event not found.")
            return

        if event.confirm_member(user_id):
            telegraph.update_page(event)
            telegraph.update_main_page_for_chat(event.chat_id)
            await query.edit_message_text(f"✅ Your participation in event '{event.title}' confirmed!")
        else:
            await query.edit_message_text("❌ Could not confirm participation.")

    @staticmethod
    async def _handle_attend_confirmed(query, event_id: str) -> None:
        """Handle participation with confirmation"""
        user_id = query.from_user.id
        event = Event.get(event_id)

        if not event:
            await query.edit_message_text("❌ Event not found.")
            return

        if event.add_member(user_id, confirmed=True):
            telegraph.update_page(event)
            telegraph.update_main_page_for_chat(event.chat_id)
            await query.edit_message_text(f"🔥 You are confirmed as a participant of event '{event.title}'!")
        else:
            await query.edit_message_text("❌ Could not join the event.")

    @staticmethod
    async def _handle_open_event(query, event_id: str) -> None:
        """Handle event opening"""
        event = Event.get(event_id)

        if not event:
            await query.edit_message_text("❌ Event not found.")
            return

        if event.telegraph_url:
            await query.edit_message_text(f"🔗 {event.telegraph_url}")
        else:
            await query.edit_message_text("❌ Event link unavailable.")

    @staticmethod
    async def _handle_set_current(query, event_id: str) -> None:
        """Handle setting current event for editing"""
        user_id = query.from_user.id
        event = Event.get(event_id)

        if not event:
            await query.edit_message_text("❌ Event not found.")
            return

        if event.creator_id != user_id:
            await query.edit_message_text("❌ You can only edit your own events.")
            return

        event.set_current_for_user(user_id, event.chat_id)
        await query.edit_message_text(
            f"✅ Event '{event.title}' set for editing.\n\n"
            "Now all setting commands will apply to this event."
        )

    @staticmethod
    async def _handle_delete_confirm(query, event_id: str) -> None:
        """Handle event deletion confirmation"""
        user_id = query.from_user.id
        event = Event.get(event_id)

        if not event:
            await query.edit_message_text("❌ Event not found.")
            return

        if event.creator_id != user_id:
            await query.edit_message_text("❌ You can only delete your own events.")
            return

        # Create confirmation keyboard
        keyboard = [
            [InlineKeyboardButton("✅ Yes, delete", callback_data=f"delete_final:{event_id}")],
            [InlineKeyboardButton("❌ Cancel", callback_data="cancel_delete")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        confirmed_count = len(event.confirmed)
        not_confirmed_count = len(event.not_confirmed)
        total_count = confirmed_count + not_confirmed_count

        await query.edit_message_text(
            f"🗑️ Are you sure you want to delete the event?\n\n"
            f"📝 {event.title}\n"
            f"👥 Participants: {total_count}\n"
            f"📅 Date: {event.date or 'not set'}\n\n"
            f"⚠️ This action cannot be undone!",
            reply_markup=reply_markup
        )

    @staticmethod
    async def _handle_delete_final(query, event_id: str) -> None:
        """Handle final event deletion"""
        user_id = query.from_user.id
        event = Event.get(event_id)

        if not event:
            await query.edit_message_text("❌ Event not found.")
            return

        if event.creator_id != user_id:
            await query.edit_message_text("❌ You can only delete your own events.")
            return

        event_title = event.title
        chat_id = event.chat_id
        if event.delete():
            telegraph.update_main_page_for_chat(chat_id)
            await query.edit_message_text(f"✅ Event '{event_title}' successfully deleted!")
        else:
            await query.edit_message_text("❌ Could not delete event.")


# Cancel function for ConversationHandler
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancel dialog"""
    await update.message.reply_text("❌ Operation cancelled.")
    return ConversationHandler.END
