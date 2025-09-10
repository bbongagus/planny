import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot
BOT_TOKEN = os.getenv("BOT_TOKEN")
# Telegraph
# Telegraph
TELEGRAPH_ACCESS_TOKEN = os.getenv("TELEGRAPH_ACCESS_TOKEN")
TELEGRAPH_AUTHOR_NAME = os.getenv("TELEGRAPH_AUTHOR_NAME")

# Redis
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379')

# Defaults
MAX_MEMBERS_DEFAULT = int(os.getenv('MAX_MEMBERS_DEFAULT', '10'))
