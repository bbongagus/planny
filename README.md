Planny - Event Management Bot For Telegram Chats

A Telegram bot for creating and managing events with Telegraph integration and automatic notifications.

## Features

- 🎉 Create events with Telegraph pages
- 👥 Manage participants (confirmed/pending)
- 📅 Set event details (date ranges, location, price, participant limit)
- 🔔 Automatic notifications 24 hours before events
- 📋 Main page with all events overview
- 💾 Redis-based data storage
- 🐳 Docker support

## Quick Start with Docker

### Prerequisites
- Docker and Docker Compose installed
- Telegram Bot Token (from @BotFather)
- Telegraph Access Token (from https://telegra.ph/api)

### 1. Clone and Setup
```bash
git clone <repository-url>
cd planny_v2/planny
cp .env.example .env
```

### 2. Configure Environment
Edit `.env` file with your tokens:
```env
BOT_TOKEN=your_telegram_bot_token_here
TELEGRAPH_ACCESS_TOKEN=your_telegraph_token_here
TELEGRAPH_AUTHOR_NAME=Planny
REDIS_URL=redis://redis:6379
MAX_MEMBERS_DEFAULT=10
```

### 3. Run with Docker
```bash
# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f planny_bot

# Stop services
docker-compose down
```

## Manual Setup (without Docker)

### Prerequisites
- Python 3.9+
- Redis server

### Installation
```bash
# Install dependencies
pip install -r requirements.txt

# Setup environment
cp .env.example .env
# Edit .env with your tokens

# Start Redis (if not running)
redis-server

# Run the bot
python main.py
```

## Commands

### Event Creation
- `/create_event [name]` - Create a new event
- `/set_description [text]` - Set event description
- `/set_date [date]` - Set event date (supports multiple formats)
- `/set_dates [start] [end]` - Set event date range
- `/set_price [amount]` - Set participation price
- `/set_location [place]` - Set event location
- `/set_members [count]` - Set participant limit
- `/delete_event` - Delete last created event

### Participation
- `/attend` - Join an event
- `/confirm` - Confirm participation
- `/attend_confirmed` - Join with immediate confirmation

### Viewing
- `/get_events` - Show all events
- `/my_events` - Show your events
- `/main_page` - Get main page with all events
- `/menu` - Show navigation menu

### Admin/Testing
- `/check_notifications` - Manually check notifications (for event creators)

## Supported Date Formats

- `2025-01-15` (YYYY-MM-DD)
- `15.01.2025` (DD.MM.YYYY)
- `15/01/2025` (DD/MM/YYYY)
- `15-01-2025` (DD-MM-YYYY)
- `2025.01.15` (YYYY.MM.DD)
- `2025/01/15` (YYYY/MM/DD)

## Notifications

The bot automatically sends notifications 24 hours before events at:
- 9:00 AM
- 12:00 PM
- 6:00 PM

Each event is notified only once using the `is_notified` flag.

## Docker Services

- **planny_bot**: Main bot application
- **redis**: Data storage and caching
- **logs**: Persistent logging (mounted volume)

## Health Checks

Both services include health checks:
- Redis: `redis-cli ping`
- Bot: Redis connection test

## Troubleshooting

### Check logs
```bash
docker-compose logs planny_bot
```

### Restart services
```bash
docker-compose restart
```

### Reset data
```bash
docker-compose down -v  # This will delete Redis data!
docker-compose up -d
```

### Manual Redis access
```bash
docker-compose exec redis redis-cli
```

## Project Structure

```
planny_v2/
├── main.py                 # Main bot application
├── config.py              # Configuration management
├── data_models.py         # Data models (User, Event, ChatMainPage)
├── handlers.py            # Command handlers
├── telegraph_manager.py   # Telegraph API manager
├── notification_service.py # Notification system
├── requirements.txt       # Python dependencies
├── .env.example          # Environment template
├── Dockerfile            # Docker image definition
├── docker-compose.yml    # Docker services configuration
├── .dockerignore         # Docker ignore rules
└── README.md             # This file
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `BOT_TOKEN` | Telegram Bot Token | Required |
| `TELEGRAPH_ACCESS_TOKEN` | Telegraph API Token | Required |
| `TELEGRAPH_AUTHOR_NAME` | Telegraph Author Name | Planny |
| `REDIS_URL` | Redis Connection URL | redis://localhost:6379 |
| `MAX_MEMBERS_DEFAULT` | Default participant limit | 10 |

## Development

### Running locally
```bash
# Install dependencies
pip install -r requirements.txt

# Start Redis
docker run -d -p 6379:6379 redis:7-alpine

# Run bot
python main.py
```

### Testing notifications
```bash
# Create an event for tomorrow
/create_event Test Event
/set_dates 2025-01-11 2025-01-11

# Manually trigger notification check
/check_notifications
