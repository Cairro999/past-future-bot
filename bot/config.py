import os
import logging

from dotenv import load_dotenv
from openai import OpenAI
import httpx

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
AI_API_KEY = os.getenv("AI_API_KEY")
AI_BASE_URL = os.getenv("AI_BASE_URL")
AI_MODEL = os.getenv("AI_MODEL", "nvidia/nemotron-3.5-super-vl-free")

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not TELEGRAM_BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN tidak diatur di file .env")

# Nonaktifkan proxy agar tidak bentrok dengan OpenAI client
for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
    os.environ.pop(key, None)

_http_client = httpx.Client(proxies={})
ai_client = OpenAI(api_key=AI_API_KEY, base_url=AI_BASE_URL, http_client=_http_client)

# Supabase REST API endpoints
SUPABASE_CHAT_URL = f"{SUPABASE_URL}/rest/v1/chat_history" if SUPABASE_URL else None
SUPABASE_ONBOARD_URL = f"{SUPABASE_URL}/rest/v1/onboarding_answers" if SUPABASE_URL else None
SUPABASE_MEMORY_URL = f"{SUPABASE_URL}/rest/v1/user_memories" if SUPABASE_URL else None
SUPABASE_FOLLOWUP_URL = f"{SUPABASE_URL}/rest/v1/follow_ups" if SUPABASE_URL else None
SUPABASE_CAPSULE_URL = f"{SUPABASE_URL}/rest/v1/time_capsules" if SUPABASE_URL else None
SUPABASE_EXPENSE_URL = f"{SUPABASE_URL}/rest/v1/expenses" if SUPABASE_URL else None

SUPABASE_HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=minimal",
} if SUPABASE_KEY else {}

# Whitelist user (keamanan): isi di .env, dipisah koma, contoh: ALLOWED_USER_IDS=123456789
# Kosong = semua user boleh (mode lama). Diisi = hanya ID itu yang dilayani bot.
_allowed_raw = os.getenv("ALLOWED_USER_IDS", "").strip()
ALLOWED_USER_IDS = [int(x) for x in _allowed_raw.split(",") if x.strip().isdigit()] if _allowed_raw else []
