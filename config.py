import os
from dotenv import load_dotenv

load_dotenv()

# إعدادات البوت الرئيسي
BOT_TOKEN = os.getenv("7721308965:AAFU-oyX-Rsb4m9p2_W0dBhXP2PRpMvJg_4")  # توكن البوت الرئيسي
API_ID = int(os.getenv("API_ID", "39111482"))
API_HASH = os.getenv("API_HASH", "5405dd5c547c4cd943ffbf38ed5f86b5")

# قاعدة البيانات
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///accounts.db")

# إعدادات النظام
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x]
LOG_CHANNEL = int(os.getenv("LOG_CHANNEL", -1001234567890))

# إعدادات الحماية
MAX_ACCOUNTS_PER_USER = 5
REQUEST_DELAY = 1  # ثانية بين الطلبات
MAX_MEMBERS_PER_BATCH = 10