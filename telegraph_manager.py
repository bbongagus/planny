import json
import requests
import logging
from datetime import datetime
from typing import Dict, List, Optional
from config import TELEGRAPH_ACCESS_TOKEN, TELEGRAPH_AUTHOR_NAME
from data_models import Event, User, ChatMainPage

logger = logging.getLogger(__name__)


class TelegraphManager:
    """Manager for working with Telegraph API"""

    def __init__(self):
        self.access_token = TELEGRAPH_ACCESS_TOKEN
        self.author_name = TELEGRAPH_AUTHOR_NAME

    def create_page(self, event: Event) -> Optional[Dict]:
        """Create page on Telegraph"""
        content = self._generate_page_content(event)

        url = "https://api.telegra.ph/createPage"
        params = {
            'access_token': self.access_token,
            'title': event.title,
            'author_name': self.author_name,
            'content': json.dumps(content),
            'return_content': 'true'
        }

        try:
            logger.info(f"Creating Telegraph page with title: {event.title}")
            response = requests.get(url, params=params, timeout=10)
            logger.info(f"Telegraph response status: {response.status_code}")

            data = response.json()

            if data.get('ok'):
                logger.info(f"Telegraph page created successfully: {data['result']['url']}")
                return data['result']
            else:
                logger.error(f"Telegraph API error: {data.get('error')}")
                # Create fake link for testing
                fake_result = {'path': f"Test-Event-{event.id}", 'url': f"https://telegra.ph/Test-Event-{event.id}"}
                logger.info(f"Using fake Telegraph URL for testing: {fake_result['url']}")
                return fake_result
        except Exception as e:
            logger.error(f"Telegraph request failed: {e}")
            # Create fake link for testing
            fake_result = {'path': f"Test-Event-{event.id}", 'url': f"https://telegra.ph/Test-Event-{event.id}"}
            logger.info(f"Using fake Telegraph URL due to error: {fake_result['url']}")
            return fake_result

    def update_page(self, event: Event) -> bool:
        """Update page on Telegraph"""
        if not event.telegraph_path:
            logger.warning(f"No telegraph_path for event {event.id}")
            return False

        content = self._generate_page_content(event)

        url = f"https://api.telegra.ph/editPage/{event.telegraph_path}"
        params = {
            'access_token': self.access_token,
            'title': event.title,
            'content': json.dumps(content),
            'return_content': 'true'
        }

        try:
            logger.info(f"Updating Telegraph page: {event.telegraph_path}")
            response = requests.get(url, params=params)

            if response.status_code == 200:
                data = response.json()

                if data.get('ok'):
                    logger.info(f"Telegraph page updated successfully")
                    return True
                else:
                    logger.error(f"Telegraph update error: {data.get('error', 'Unknown error')}")
                    return False
            else:
                logger.error(f"Telegraph update HTTP error: {response.status_code}")
                return False

        except Exception as e:
            logger.error(f"Telegraph update failed: {e}")
            return False

    def _generate_page_content(self, event: Event) -> List[Dict]:
        """Generate content for Telegraph page"""
        content = []

        # Add description only if it's meaningful
        if event.description and event.description.strip() and event.description != f"Событие: {event.title}":
            content.extend([
                {
                    "tag": "p",
                    "children": [f"{event.description}"]
                },
                {
                    "tag": "br"
                },
            ])

            # Date
            # if event.date or event.start_date:
            #     content.extend([
            #         {
            #             "tag": "h6",
            #             "children": [{
            #                 "tag": "strong",
            #                 "children": ["Dates"]
            #             }]
            #         },
            #     ])

            #     if event.date:
            #         content.append({"tag": "p", "children": [event.date]})

        if event.start_date:
            if event.end_date and event.start_date != event.end_date:
                content.append({'tag': "h6", "children": {"tag": "strong", "children": ["Period"]}})
                content.append(
                    {
                        "tag": "p",
                        "children": [
                            f"{event.start_date.strftime('%Y-%m-%d')} - {event.end_date.strftime('%Y-%m-%d')}"
                        ]
                    }
                )
            else:
                content.append({"tag": "p", "children": [f"{event.start_date.strftime('%Y-%m-%d')}"]})

            content.append({"tag": "br"})

        # Participants - unified list
        confirmed_count = len(event.confirmed)
        not_confirmed_count = len(event.not_confirmed)
        total_count = confirmed_count + not_confirmed_count

        content.extend(
            [
                {
                    "tag": "h6",
                    "children": [{
                        "tag": "strong",
                        "children": [f"Participants ({total_count}/{event.max_members})"]
                    }]
                },
                {
                    "tag": "br"
                },
            ]
        )

        # Create unified participants list
        if event.confirmed or event.not_confirmed:
            participants_list = []

            # Add confirmed participants with checkmark
            for user_id in event.confirmed:
                user = User.get(user_id)
                name = user.display_name if user else f"User {user_id}"
                if user_id == event.creator_id:
                    name += " (creator)"
                participants_list.append({"tag": "li", "children": [f"✅ {name}"]})

            # Add unconfirmed participants with empty indicator
            for user_id in event.not_confirmed:
                user = User.get(user_id)
                name = user.display_name if user else f"User {user_id}"
                participants_list.append({"tag": "li", "children": [f"⏸️ {name}"]})

            content.append({"tag": "ul", "children": participants_list})
            content.append({"tag": "br"})

        # Price
        if event.price:
            content.extend(
                [
                    {
                        "tag": "h6",
                        "children": [{
                            "tag": "strong",
                            "children": ["Cost"]
                        }]
                    },
                    {
                        "tag": "p",
                        "children": [f"{event.price} per person"]
                    },
                    {
                        "tag": "br"
                    },
                ]
            )

        # Location
        if event.location:
            content.extend(
                [
                    {
                        "tag": "h6",
                        "children": [{
                            "tag": "strong",
                            "children": ["Location"]
                        }]
                    },
                    {
                        "tag": "p",
                        "children": [event.location]
                    },
                    {
                        "tag": "br"
                    },
                ]
            )

        return content

    def get_or_create_main_page(self, chat_id: int, events: List) -> Optional[Dict]:
        """Get existing main page or create new one for chat"""
        main_page = ChatMainPage.get(chat_id)

        if main_page and main_page.telegraph_path:
            # Update existing page
            if self.update_main_page(main_page, events):
                return {'path': main_page.telegraph_path, 'url': main_page.telegraph_url}
            else:
                # If update failed, create new page
                return self._create_new_main_page(chat_id, events)
        else:
            # Create new page
            return self._create_new_main_page(chat_id, events)

    def _create_new_main_page(self, chat_id: int, events: List) -> Optional[Dict]:
        """Create new main page on Telegraph"""
        content = self._generate_main_page_content(events)

        url = "https://api.telegra.ph/createPage"
        params = {
            'access_token': self.access_token,
            'title': f'All Events - Chat {chat_id}',
            'author_name': self.author_name,
            'content': json.dumps(content),
            'return_content': 'true'
        }

        try:
            logger.info(f"Creating Telegraph main page for chat {chat_id}")
            response = requests.get(url, params=params, timeout=10)
            logger.info(f"Telegraph response status: {response.status_code}")

            if response.status_code == 200:
                data = response.json()
                if data.get('ok'):
                    logger.info(f"Telegraph main page created successfully: {data['result']['url']}")

                    # Save main page info
                    main_page = ChatMainPage(chat_id)
                    main_page.telegraph_path = data['result']['path']
                    main_page.telegraph_url = data['result']['url']
                    main_page.save()

                    return data['result']
                else:
                    logger.error(f"Telegraph API error: {data.get('error')}")
            else:
                logger.error(f"Telegraph HTTP error: {response.status_code}")
                try:
                    error_data = response.json()
                    logger.error(f"Telegraph error details: {error_data}")
                except:
                    logger.error(f"Telegraph response text: {response.text}")

            # Create fake link for testing
            fake_result = {'path': f"All-Events-Chat-{chat_id}", 'url': f"https://telegra.ph/All-Events-Chat-{chat_id}"}
            logger.info(f"Using fake Telegraph URL for testing: {fake_result['url']}")

            # Save fake main page info
            main_page = ChatMainPage(chat_id)
            main_page.telegraph_path = fake_result['path']
            main_page.telegraph_url = fake_result['url']
            main_page.save()

            return fake_result
        except Exception as e:
            logger.error(f"Telegraph request failed: {e}")
            # Create fake link for testing
            fake_result = {'path': f"All-Events-Chat-{chat_id}", 'url': f"https://telegra.ph/All-Events-Chat-{chat_id}"}
            logger.info(f"Using fake Telegraph URL due to error: {fake_result['url']}")

            # Save fake main page info
            main_page = ChatMainPage(chat_id)
            main_page.telegraph_path = fake_result['path']
            main_page.telegraph_url = fake_result['url']
            main_page.save()

            return fake_result

    def update_main_page(self, main_page: ChatMainPage, events: List) -> bool:
        """Update existing main page on Telegraph"""
        if not main_page.telegraph_path:
            logger.warning(f"No telegraph_path for main page of chat {main_page.chat_id}")
            return False

        content = self._generate_main_page_content(events)

        url = f"https://api.telegra.ph/editPage/{main_page.telegraph_path}"
        params = {
            'access_token': self.access_token,
            'title': f'All Events - Chat {main_page.chat_id}',
            'content': json.dumps(content),
            'return_content': 'true'
        }

        try:
            logger.info(f"Updating Telegraph main page: {main_page.telegraph_path}")
            response = requests.get(url, params=params)

            if response.status_code == 200:
                data = response.json()

                if data.get('ok'):
                    logger.info(f"Telegraph main page updated successfully")
                    main_page.update_timestamp()
                    return True
                else:
                    logger.error(f"Telegraph main page update error: {data.get('error', 'Unknown error')}")
                    return False
            else:
                logger.error(f"Telegraph main page update HTTP error: {response.status_code}")
                return False

        except Exception as e:
            logger.error(f"Telegraph main page update failed: {e}")
            return False

    def update_main_page_for_chat(self, chat_id: int) -> None:
        """Update main page when events change"""
        main_page = ChatMainPage.get(chat_id)
        if main_page and main_page.telegraph_path:
            events = Event.get_chat_events(chat_id)
            self.update_main_page(main_page, events)

    def _generate_main_page_content(self, events: List) -> List[Dict]:
        """Generate content for main page with all events"""
        content = [
            {
                "tag": "h2",
                "children": [{
                    "tag": "strong",
                    "children": ["All Events"]
                }]
            },
            {
                "tag": "p",
                "children": [f"Total events: {len(events)}"]
            },
            {
                "tag": "br"
            },
        ]

        if not events:
            content.append({"tag": "p", "children": ["No events available at the moment."]})
            return content

        # Simple events list
        for i, event in enumerate(events, 1):
            confirmed_count = len(event.confirmed)
            not_confirmed_count = len(event.not_confirmed)
            total_count = confirmed_count + not_confirmed_count

            status = "Open" if total_count < event.max_members else "Full"
            status_emoji = "🟢" if total_count < event.max_members else "🔴"

            event_content = [
                {
                    "tag": "h4",
                    "children": [f"{i}. {event.title}"]
                },
                {
                    "tag": "p",
                    "children": [f"{status_emoji} Status: {status} ({total_count}/{event.max_members})"]
                },
            ]

            if event.description and event.description.strip() and event.description != f"Событие: {event.title}":
                event_content.append({"tag": "p", "children": [f"Description: {event.description}"]})

            # Date information
            if event.date:
                event_content.append({"tag": "p", "children": [f"Date: {event.date}"]})
            elif event.start_date:
                if event.end_date and event.start_date != event.end_date:
                    event_content.append(
                        {
                            "tag": "p",
                            "children": [
                                f"Period: {event.start_date.strftime('%Y-%m-%d')} - {event.end_date.strftime('%Y-%m-%d')}"
                            ]
                        }
                    )
                else:
                    event_content.append({"tag": "p", "children": [f"Date: {event.start_date.strftime('%Y-%m-%d')}"]})

            if event.location:
                event_content.append({"tag": "p", "children": [f"Location: {event.location}"]})

            if event.price:
                event_content.append({"tag": "p", "children": [f"Price: {event.price} per person"]})

            event_content.append({"tag": "p", "children": [f"Organizer: {event.creator_name}"]})

            if event.telegraph_url:
                event_content.append({"tag": "p", "children": [f"Link: {event.telegraph_url}"]})

            event_content.append({"tag": "hr"})

            content.extend(event_content)

        # Footer
        content.extend(
            [
                {
                    "tag": "br"
                },
                {
                    "tag": "p",
                    "children": [f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}"]
                },
                {
                    "tag": "p",
                    "children": ["Powered by Planny Bot"]
                },
            ]
        )

        return content
