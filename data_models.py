import json
import logging
import redis
import uuid
from datetime import datetime
from typing import Dict, List, Optional
from config import REDIS_URL, MAX_MEMBERS_DEFAULT

logger = logging.getLogger(__name__)

# Подключение к Redis
r = redis.from_url(REDIS_URL, decode_responses=True)


class User:
    """Модель пользователя"""

    def __init__(
        self, user_id: int, username: str = '', first_name: str = '', last_name: str = '', display_name: str = ''
    ):
        self.user_id = user_id
        self.username = username
        self.first_name = first_name
        self.last_name = last_name
        self.display_name = display_name or username or f"User {user_id}"

    def save(self) -> None:
        """Сохранить пользователя в Redis"""
        user_data = {
            'user_id': self.user_id,
            'username': self.username,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'display_name': self.display_name
        }
        r.hset(f"user:{self.user_id}", mapping=user_data)

    @classmethod
    def get(cls, user_id: int) -> Optional['User']:
        """Получить пользователя из Redis"""
        user_data = r.hgetall(f"user:{user_id}")
        if not user_data:
            return None

        return cls(
            user_id=int(user_data['user_id']),
            username=user_data.get('username', ''),
            first_name=user_data.get('first_name', ''),
            last_name=user_data.get('last_name', ''),
            display_name=user_data.get('display_name', f"User {user_id}")
        )


class Event:
    """Модель события"""

    def __init__(
        self,
        title: str,
        creator_id: int,
        creator_name: str,
        chat_id: int,
        description: str = '',
        event_id: str = None
    ):
        self.id = event_id or str(uuid.uuid4())[:8]
        self.title = title
        self.description = description or f"-"
        self.creator_id = creator_id
        self.creator_name = creator_name
        self.chat_id = chat_id
        self.confirmed = [creator_id]  # Создатель автоматически подтвержден
        self.not_confirmed = []
        self.max_members = MAX_MEMBERS_DEFAULT
        self.price = None
        self.location = None
        self.date = None
        self.start_date = None
        self.end_date = None
        self.is_notified = False
        self.created_at = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.telegraph_path = None
        self.telegraph_url = None

    def save(self) -> None:
        """Сохранить событие в Redis"""
        event_data = {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'creator_id': self.creator_id,
            'creator_name': self.creator_name,
            'chat_id': self.chat_id,
            'confirmed': json.dumps(self.confirmed),
            'not_confirmed': json.dumps(self.not_confirmed),
            'max_members': self.max_members,
            'price': self.price if self.price is not None else 'None',
            'location': self.location or '',
            'date': self.date or '',
            'start_date': self.start_date.isoformat() if self.start_date else '',
            'end_date': self.end_date.isoformat() if self.end_date else '',
            'is_notified': str(self.is_notified),
            'created_at': self.created_at,
            'telegraph_path': self.telegraph_path or '',
            'telegraph_url': self.telegraph_url or ''
        }

        # Сохраняем событие
        r.hset(f"event:{self.id}", mapping=event_data)
        # Добавляем в список событий чата
        r.sadd(f"chat:{self.chat_id}:events", self.id)
        # Добавляем в список событий создателя в этом чате
        r.sadd(f"chat:{self.chat_id}:user:{self.creator_id}:events", self.id)

    @classmethod
    def get(cls, event_id: str) -> Optional['Event']:
        """Получить событие из Redis"""
        event_data = r.hgetall(f"event:{event_id}")
        if not event_data:
            return None

        # Check for required fields
        required_fields = ['title', 'creator_id', 'creator_name', 'chat_id', 'description', 'id']
        for field in required_fields:
            if field not in event_data:
                logger.warning(f"Event {event_id} missing required field: {field}")
                return None

        try:
            event = cls(
                title=event_data['title'],
                creator_id=int(event_data['creator_id']),
                creator_name=event_data['creator_name'],
                chat_id=int(event_data['chat_id']),
                description=event_data['description'],
                event_id=event_data['id']
            )
        except (ValueError, KeyError) as e:
            logger.error(f"Error creating event {event_id}: {e}")
            return None

        # Восстанавливаем данные
        event.confirmed = json.loads(event_data['confirmed']) if event_data['confirmed'] else []
        event.not_confirmed = json.loads(event_data['not_confirmed']) if event_data['not_confirmed'] else []
        event.max_members = int(event_data['max_members'])
        event.price = float(event_data['price']) if event_data['price'] != 'None' else None
        event.location = event_data['location'] if event_data['location'] else None
        event.date = event_data['date'] if event_data['date'] else None

        # Parse dates
        if event_data.get('start_date'):
            try:
                event.start_date = datetime.fromisoformat(event_data['start_date']).date()
            except:
                event.start_date = None
        else:
            event.start_date = None

        if event_data.get('end_date'):
            try:
                event.end_date = datetime.fromisoformat(event_data['end_date']).date()
            except:
                event.end_date = None
        else:
            event.end_date = None

        event.is_notified = event_data.get('is_notified', 'False') == 'True'
        event.created_at = event_data['created_at']
        event.telegraph_path = event_data['telegraph_path'] if event_data['telegraph_path'] else None
        event.telegraph_url = event_data['telegraph_url'] if event_data['telegraph_url'] else None

        return event

    @classmethod
    def get_chat_events(cls, chat_id: int) -> List['Event']:
        """Получить все события чата"""
        event_ids = r.smembers(f"chat:{chat_id}:events")
        events = []
        for event_id in event_ids:
            event = cls.get(event_id)
            if event:
                events.append(event)
        return events

    @classmethod
    def get_user_events(cls, user_id: int, chat_id: int) -> List['Event']:
        """Получить события пользователя в конкретном чате"""
        event_ids = r.smembers(f"chat:{chat_id}:user:{user_id}:events")
        events = []
        for event_id in event_ids:
            event = cls.get(event_id)
            if event:
                events.append(event)
        return events

    def add_member(self, user_id: int, confirmed: bool = False) -> bool:
        """Добавить участника к событию"""
        # Проверяем, не участвует ли уже
        if user_id in self.confirmed or user_id in self.not_confirmed:
            return False

        # Проверяем лимит участников
        total_members = len(self.confirmed) + len(self.not_confirmed)
        if total_members >= self.max_members:
            return False

        # Добавляем участника
        if confirmed:
            self.confirmed.append(user_id)
        else:
            self.not_confirmed.append(user_id)

        self.save()
        return True

    def confirm_member(self, user_id: int) -> bool:
        """Подтвердить участие пользователя"""
        if user_id not in self.not_confirmed:
            return False

        self.not_confirmed.remove(user_id)
        self.confirmed.append(user_id)
        self.save()
        return True

    def delete(self) -> bool:
        """Удалить событие"""
        # Удаляем событие из Redis
        r.delete(f"event:{self.id}")
        # Удаляем из списка событий чата
        r.srem(f"chat:{self.chat_id}:events", self.id)
        # Удаляем из списка событий создателя в этом чате
        r.srem(f"chat:{self.chat_id}:user:{self.creator_id}:events", self.id)
        return True

    def set_current_for_user(self, user_id: int, chat_id: int) -> None:
        """Установить как текущее редактируемое событие для пользователя в чате"""
        r.set(f"chat:{chat_id}:user:{user_id}:current_event", self.id)

    @classmethod
    def get_current_for_user(cls, user_id: int, chat_id: int) -> Optional['Event']:
        """Получить текущее редактируемое событие пользователя в чате"""
        event_id = r.get(f"chat:{chat_id}:user:{user_id}:current_event")
        if event_id:
            return cls.get(event_id)
        return None

    def to_dict(self) -> Dict:
        """Преобразовать в словарь для совместимости"""
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'creator_id': self.creator_id,
            'creator_name': self.creator_name,
            'chat_id': self.chat_id,
            'confirmed': self.confirmed,
            'not_confirmed': self.not_confirmed,
            'max_members': self.max_members,
            'price': self.price,
            'location': self.location,
            'date': self.date,
            'start_date': self.start_date,
            'end_date': self.end_date,
            'is_notified': self.is_notified,
            'created_at': self.created_at,
            'telegraph_path': self.telegraph_path,
            'telegraph_url': self.telegraph_url
        }


class ChatMainPage:
    """Model for chat main page"""

    def __init__(self, chat_id: int):
        self.chat_id = chat_id
        self.telegraph_path = None
        self.telegraph_url = None
        self.created_at = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.updated_at = self.created_at

    def save(self) -> None:
        """Save main page info to Redis"""
        page_data = {
            'chat_id': self.chat_id,
            'telegraph_path': self.telegraph_path or '',
            'telegraph_url': self.telegraph_url or '',
            'created_at': self.created_at,
            'updated_at': self.updated_at
        }
        r.hset(f"chat:{self.chat_id}:main_page", mapping=page_data)

    @classmethod
    def get(cls, chat_id: int) -> Optional['ChatMainPage']:
        """Get main page info from Redis"""
        page_data = r.hgetall(f"chat:{chat_id}:main_page")
        if not page_data:
            return None

        page = cls(int(page_data['chat_id']))
        page.telegraph_path = page_data['telegraph_path'] if page_data['telegraph_path'] else None
        page.telegraph_url = page_data['telegraph_url'] if page_data['telegraph_url'] else None
        page.created_at = page_data['created_at']
        page.updated_at = page_data['updated_at']

        return page

    def update_timestamp(self) -> None:
        """Update the last modified timestamp"""
        self.updated_at = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.save()


class NotificationManager:
    """Manager for event notifications"""

    @staticmethod
    def get_events_for_tomorrow() -> List[Event]:
        """Get events that start tomorrow and haven't been notified"""
        from datetime import date, timedelta

        tomorrow = date.today() + timedelta(days=1)
        events_to_notify = []

        # Get all event IDs from Redis
        all_keys = r.keys("event:*")

        for key in all_keys:
            event_id = key.split(":")[1]
            event = Event.get(event_id)

            if event and event.start_date and not event.is_notified:
                if event.start_date == tomorrow:
                    events_to_notify.append(event)

        return events_to_notify

    @staticmethod
    def mark_event_as_notified(event: Event) -> None:
        """Mark event as notified"""
        event.is_notified = True
        event.save()

    @staticmethod
    def get_events_by_chat(chat_id: int) -> List[Event]:
        """Get events for specific chat that need notification"""
        all_events = NotificationManager.get_events_for_tomorrow()
        return [event for event in all_events if event.chat_id == chat_id]
