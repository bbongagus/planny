#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import logging
import asyncio
from telegram import Update
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ConversationHandler, MessageHandler, filters
from config import BOT_TOKEN
from handlers import EventHandlers, CallbackHandlers, cancel, WAITING_EVENT_NAME, WAITING_DATE, WAITING_PRICE, WAITING_LOCATION, WAITING_MEMBERS, WAITING_DESCRIPTION, WAITING_DATES
from notification_service import get_notification_service

# Настройка логирования
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)


async def start_command(update: Update, context) -> None:
    """Обработчик команды /start"""
    user = update.effective_user

    welcome_text = (
        f"Hello, {user.first_name}! 👋\n\n"
        "I'm Planny - an event management bot.\n"
        "Create events, invite friends and manage participants!\n\n"
        "📋 *Available commands:*\n\n"
        "🎉 *Event creation:*\n"
        "/create_event [name] - create event and get Telegraph link\n\n"
        "⚙️ *Event settings:*\n"
        "/set_description [text] - set event description\n"
        "/set_date [date] - set event date\n"
        "/set_dates [start] [end] - set event date range\n"
        "/set_price [amount] - set participation price\n"
        "/set_location [place] - set event location\n"
        "/set_members [count] - set participant limit\n"
        "/delete_event - delete last created event\n\n"
        "👥 *Participation:*\n"
        "/attend - join event\n"
        "/confirm - confirm participation\n"
        "/attend_confirmed - join with confirmation\n\n"
        "📋 *View:*\n"
        "/get_events - show all events with links\n"
        "/my_events - show your events\n"
        "/main_page - create main page with all events\n"
        "/menu - show navigation menu\n"
        "/help - list all commands\n\n"
        "💡 *Tip:* After creating an event, all setting commands apply to the last created event."
    )

    await update.message.reply_text(welcome_text, parse_mode='Markdown')


async def help_command(update: Update, context) -> None:
    """Обработчик команды /help"""
    help_text = (
        "📋 *Planny Bot - Help*\n\n"
        "🎉 *Event creation:*\n"
        "/create_event Name - create event and get Telegraph link\n"
        "Example: `/create_event Playing Padel`\n\n"
        "⚙️ *Event settings:*\n"
        "/set_description Text - set event description\n"
        "Example: `/set_description Playing padel on the court`\n\n"
        "/set_date Date - set event date\n"
        "Example: `/set_date January 15 18:00`\n\n"
        "/set_dates StartDate EndDate - set event date range\n"
        "Example: `/set_dates 2025-01-15 2025-01-20`\n\n"
        "/set_price Amount - set participation price\n"
        "Example: `/set_price 1500`\n\n"
        "/set_location Place - set event location\n"
        "Example: `/set_location Moscow, Red Square`\n\n"
        "/set_members Count - set participant limit\n"
        "Example: `/set_members 20`\n\n"
        "/delete_event - delete last created event\n\n"
        "👥 *Event participation:*\n"
        "/attend - choose event to join\n"
        "/confirm - confirm participation in events\n"
        "/attend_confirmed - join with confirmation\n\n"
        "📋 *View events:*\n"
        "/get_events - show all events with links\n"
        "/my_events - show your events\n"
        "/main_page - create main page with all events\n"
        "/menu - show navigation menu\n\n"
        "💡 *Important:* Setting commands apply to your last created event."
    )
    await update.message.reply_text(help_text, parse_mode='Markdown')


async def start_notification_service(application):
    """Start the notification service in background"""
    try:
        bot = application.bot
        notification_service = get_notification_service(bot)

        # Start notification loop in background
        asyncio.create_task(notification_service.start_notification_loop())
        logger.info("Notification service started")
    except Exception as e:
        logger.error(f"Failed to start notification service: {e}")


def main() -> None:
    """Основная функция запуска бота"""
    # Создаем приложение
    application = Application.builder().token(BOT_TOKEN).build()

    # Обработчики основных команд
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))

    # ConversationHandler for event creation
    create_event_conv = ConversationHandler(
        entry_points=[CommandHandler("create_event", EventHandlers.create_event)],
        states={
            WAITING_EVENT_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, EventHandlers.handle_event_name)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    application.add_handler(create_event_conv)

    # ConversationHandler for setting date
    set_date_conv = ConversationHandler(
        entry_points=[CommandHandler("set_date", EventHandlers.set_date)],
        states={
            WAITING_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, EventHandlers.handle_date)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    application.add_handler(set_date_conv)

    # ConversationHandler for setting price
    set_price_conv = ConversationHandler(
        entry_points=[CommandHandler("set_price", EventHandlers.set_price)],
        states={
            WAITING_PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, EventHandlers.handle_price)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    application.add_handler(set_price_conv)

    # ConversationHandler for setting location
    set_location_conv = ConversationHandler(
        entry_points=[CommandHandler("set_location", EventHandlers.set_location)],
        states={
            WAITING_LOCATION: [MessageHandler(filters.TEXT & ~filters.COMMAND, EventHandlers.handle_location)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    application.add_handler(set_location_conv)

    # ConversationHandler for setting member limit
    set_members_conv = ConversationHandler(
        entry_points=[CommandHandler("set_members", EventHandlers.set_members_count)],
        states={
            WAITING_MEMBERS: [MessageHandler(filters.TEXT & ~filters.COMMAND, EventHandlers.handle_members)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    application.add_handler(set_members_conv)

    # ConversationHandler for setting description
    set_description_conv = ConversationHandler(
        entry_points=[CommandHandler("set_description", EventHandlers.set_description)],
        states={
            WAITING_DESCRIPTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, EventHandlers.handle_description)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    application.add_handler(set_description_conv)

    # ConversationHandler for setting dates range
    set_dates_conv = ConversationHandler(
        entry_points=[CommandHandler("set_dates", EventHandlers.set_dates)],
        states={
            WAITING_DATES: [MessageHandler(filters.TEXT & ~filters.COMMAND, EventHandlers.handle_dates)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    application.add_handler(set_dates_conv)

    # Participation and view commands
    application.add_handler(CommandHandler("attend", EventHandlers.attend))
    application.add_handler(CommandHandler("confirm", EventHandlers.confirm))
    application.add_handler(CommandHandler("attend_confirmed", EventHandlers.attend_confirmed))
    application.add_handler(CommandHandler("get_events", EventHandlers.get_events))
    application.add_handler(CommandHandler("my_events", EventHandlers.my_events))
    application.add_handler(CommandHandler("delete_event", EventHandlers.delete_event))
    application.add_handler(CommandHandler("menu", EventHandlers.menu))
    application.add_handler(CommandHandler("main_page", EventHandlers.main_page))
    application.add_handler(CommandHandler("check_notifications", EventHandlers.check_notifications))

    # Callback обработчик для кнопок
    application.add_handler(CallbackQueryHandler(CallbackHandlers.handle_callback))

    # Start the bot
    logger.info("Starting Planny v2 bot...")

    # Start notification service
    if application.job_queue:
        application.job_queue.run_once(start_notification_service, when=1)

    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()
