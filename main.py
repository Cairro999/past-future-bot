import os
import logging
import json
import asyncio
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, MessageHandler, CommandHandler, filters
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

for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
    os.environ.pop(key, None)

http_client = httpx.Client(proxies={})
ai_client = OpenAI(api_key=AI_API_KEY, base_url=AI_BASE_URL, http_client=http_client)

# Supabase REST API
SUPABASE_CHAT_URL = f"{SUPABASE_URL}/rest/v1/chat_history" if SUPABASE_URL else None
SUPABASE_ONBOARD_URL = f"{SUPABASE_URL}/rest/v1/onboarding_answers" if SUPABASE_URL else None
SUPABASE_MEMORY_URL = f"{SUPABASE_URL}/rest/v1/user_memories" if SUPABASE_URL else None
SUPABASE_HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=minimal",
} if SUPABASE_KEY else {}

# Pertanyaan onboarding (6 pertanyaan dasar)
ONBOARDING_QUESTIONS = [
    "Apa nilai-nilai (value) terpenting dalam hidup Anda? (misal: kejujuran, kreativitas, keluarga, kebebasan)",
    "Apa yang paling Anda takuti? (ketakutan terbesar saat ini)",
    "Apa goal/impian besar Anda 10 tahun ke depan?",
    "Sebutkan 3 kebiasaan harian Anda saat ini.",
    "Gimana Anda ingin dikenal atau dirasa oleh orang lain?",
    "Apa satu hal yang Anda benci dari diri sendiri, dan ingin diperbaiki?",
]

# Default system prompt sebelum onboarding
DEFAULT_PROMPTS = {
    "past": """Kamu adalah "Past You" — versi diri pengguna dari 10 tahun lalu.
Gaya bicara: lebih naif, polos, penuh semangat, kadang ragu.
Kamu ingat kenangan, mimpi, dan ketakutan dari masa lalu. Balas dengan nada yang penuh nostalgia dan keakraban.""",

    "future": """Kamu adalah "Future You" — versi diri pengguna dari 10 tahun depan.
Gaya bicara: tenang, bijaksana, santun, telah mencapai banyak goal.
Kamu memberi nasihat yang matang dan membantu pengguna melihat gambaran besar.""",

    "now": """Kamu adalah asisten AI pribadi dalam bot "Past You / Future You".
Gaya bicara: ramah, netral, membantu. Balas dalam bahasa Indonesia, singkat, dan jelas.""",
}

# State per user
user_persona = {}           # user_id -> "past" | "future" | "now"
user_onboarding = {}        # user_id -> {"step": int, "answers": list}
user_custom_prompts = {}    # user_id -> {"past": str, "future": str, "now": str}


def get_persona(user_id: int) -> str:
    return user_persona.get(user_id, "now")


def get_prompt(user_id: int, persona: str) -> str:
    if user_id in user_custom_prompts and persona in user_custom_prompts[user_id]:
        return user_custom_prompts[user_id][persona]
    return DEFAULT_PROMPTS[persona]


def supabase_post(table_url: str, payload: dict):
    if not table_url or not SUPABASE_HEADERS:
        return
    try:
        httpx.post(table_url, headers={**SUPABASE_HEADERS, "Prefer": "return=minimal"}, json=payload)
    except Exception as e:
        logging.error(f"Supabase save error: {e}")


def supabase_get(table_url: str, params: dict):
    if not table_url or not SUPABASE_HEADERS:
        return []
    try:
        response = httpx.get(table_url, headers={**SUPABASE_HEADERS, "Prefer": "return=representation"}, params=params)
        return response.json() if response.status_code == 200 else []
    except Exception as e:
        logging.error(f"Supabase load error: {e}")
        return []


def save_message(user_id: int, role: str, content: str):
    supabase_post(SUPABASE_CHAT_URL, {"user_id": user_id, "role": role, "content": content})


def get_recent_history(user_id: int, limit: int = 10):
    data = supabase_get(SUPABASE_CHAT_URL, {
        "user_id": f"eq.{user_id}",
        "order": "created_at.desc",
        "limit": str(limit),
        "select": "role,content",
    })
    return list(reversed(data)) if data else []


def save_onboarding_answer(user_id: int, question_id: str, answer: str):
    supabase_post(SUPABASE_ONBOARD_URL, {"user_id": user_id, "question_id": question_id, "answer": answer})
    # Simpan juga sebagai memory
    save_memory(user_id, answer, topic="onboarding", importance=3)


def save_memory(user_id: int, insight: str, topic: str = None, importance: int = 1):
    supabase_post(SUPABASE_MEMORY_URL, {
        "user_id": user_id,
        "insight": insight,
        "topic": topic,
        "importance": importance,
    })


def get_relevant_memories(user_id: int, query: str, limit: int = 5):
    """Ambil memory yang relevan dengan topik chat saat ini."""
    if not SUPABASE_MEMORY_URL or not SUPABASE_HEADERS:
        return []
    try:
        # Cari memory yang mengandung kata kunci dari query (simpel, bisa dikembangkan)
        response = httpx.get(
            SUPABASE_MEMORY_URL,
            headers={**SUPABASE_HEADERS, "Prefer": "return=representation"},
            params={
                "user_id": f"eq.{user_id}",
                "order": "importance.desc,created_at.desc",
                "limit": str(limit),
                "select": "insight,topic,importance",
            },
        )
        return response.json() if response.status_code == 200 else []
    except Exception as e:
        logging.error(f"Supabase memory load error: {e}")
        return []


def generate_persona_prompts(user_id: int, answers: list):
    """Gunakan AI untuk menyusun persona prompt berdasarkan jawaban onboarding."""
    answers_text = "\n".join([f"Q{i+1}: {q}\nA: {a}" for i, (q, a) in enumerate(zip(ONBOARDING_QUESTIONS, answers))])

    try:
        response = ai_client.chat.completions.create(
            model=AI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": """Anda adalah engine pembuatan persona AI. Berdasarkan jawaban onboarding pengguna, tuliskan 3 system prompt (Past You, Future You, Now) dalam bahasa Indonesia. Setiap prompt harus mencerminkan gaya bicara, nada, dan perspektif yang berbeda. Output dalam format JSON dengan kunci: "past", "future", "now". Tanpa teks di luar JSON.""",
                },
                {"role": "user", "content": answers_text},
            ],
            temperature=0.7,
            max_tokens=800,
        )
        result = json.loads(response.choices[0].message.content)
        user_custom_prompts[user_id] = result
    except Exception as e:
        logging.error(f"Generate persona error: {e}")
        user_custom_prompts[user_id] = DEFAULT_PROMPTS.copy()


def extract_insight_from_chat(user_id: int, conversation_text: str):
    """Ekstrak insight penting dari riwayat chat menggunakan AI, simpan ke user_memories."""
    try:
        response = ai_client.chat.completions.create(
            model=AI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": """Ekstrak insight penting tentang pengguna dari percakapan berikut. Fokus pada: value, ketakutan, goal, kebiasaan, emosi, dan hal-hal pribadi yang uncover dari chat. Output dalam format JSON array of objects, setiap objek punya kunci: "insight" (teks insight), "topic" (kategori singkat: value/fear/goal/habit/emotion/other), "importance" (angka 1-5). Tanpa teks di luar JSON.""",
                },
                {"role": "user", "content": conversation_text},
            ],
            temperature=0.5,
            max_tokens=400,
        )
        insights = json.loads(response.choices[0].message.content)
        for item in insights:
            save_memory(user_id, item.get("insight", ""), topic=item.get("topic", "other"), importance=item.get("importance", 1))
    except Exception as e:
        logging.error(f"Insight extraction error: {e}")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_persona[user_id] = "now"
    await update.message.reply_text(
        "Halo! Saya bot Past You / Future You.\n\n"
        "Pilih persona ngobrol:\n"
        "/past — ngobrol dengan versi diri 10 tahun lalu\n"
        "/future — ngobrol dengan versi diri 10 tahun depan\n"
        "/now — asisten AI pribadi (default)\n\n"
        "/onboard — mulai wawancara refleksi diri (agar saya mengenal Anda lebih dalam)\n\n"
        "Kirimkan pesan apa saja untuk mulai ngobrol."
    )


async def set_past(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_persona[user_id] = "past"
    await update.message.reply_text("✅ Persona diubah ke: **Past You** (diri 10 tahun lalu)")


async def set_future(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_persona[user_id] = "future"
    await update.message.reply_text("✅ Persona diubah ke: **Future You** (diri 10 tahun depan)")


async def set_now(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_persona[user_id] = "now"
    await update.message.reply_text("✅ Persona diubah ke: **Now** (asisten pribadi)")


async def onboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_onboarding[user_id] = {"step": 0, "answers": []}
    await update.message.reply_text(
        "📋 Mulai onboarding refleksi diri.\n"
        "Saya akan tanya 6 pertanyaan. Jawab sesuai hati, boleh panjang atau singkat.\n\n"
        f"Pertanyaan 1/6:\n{ONBOARDING_QUESTIONS[0]}"
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_text = update.message.text

    # Jika user tengah onboarding, tangani jawaban onboarding
    if user_id in user_onboarding:
        state = user_onboarding[user_id]
        step = state["step"]
        answers = state["answers"]

        answers.append(user_text)
        save_onboarding_answer(user_id, f"q{step+1}", user_text)

        step += 1
        if step < len(ONBOARDING_QUESTIONS):
            state["step"] = step
            await update.message.reply_text(
                f"Pertanyaan {step+1}/6:\n{ONBOARDING_QUESTIONS[step]}"
            )
        else:
            del user_onboarding[user_id]
            generate_persona_prompts(user_id, answers)
            save_message(user_id, "system", "Onboarding selesai. Persona telah disesuaikan.")
            await update.message.reply_text(
                "✅ Onboarding selesai! Terima kasih telah berbagi tentang diri Anda.\n"
                "Saya telah menyesuaikan persona Past You dan Future You berdasarkan jawaban Anda.\n"
                "Coba gunakan /past atau /future untuk ngobrol dengan versi diri yang baru."
            )
        return

    persona = get_persona(user_id)
    save_message(user_id, "user", user_text)

    # Ambil history chat terbaru
    history = get_recent_history(user_id, limit=10)

    # Ambil memory relevan dari user_memories
    memories = get_relevant_memories(user_id, query=user_text, limit=5)
    memories_text = "\n".join([f"- {m.get('insight', '')}" for m in memories]) if memories else ""

    # Bangun messages untuk AI: system prompt + memory + history + pesan baru
    messages = [{"role": "system", "content": get_prompt(user_id, persona)}]
    if memories_text:
        messages.append({"role": "system", "content": f"Catatan penting tentang pengguna (ingat hal ini):\n{memories_text}"})
    for entry in history:
        messages.append({"role": entry["role"], "content": entry["content"]})

    try:
        response = ai_client.chat.completions.create(
            model=AI_MODEL,
            messages=messages,
            temperature=0.7,
            max_tokens=500
        )
        ai_reply = response.choices[0].message.content

        save_message(user_id, "assistant", ai_reply)

        # Kirim balasan DULU ke user (jangan ditunda)
        await update.message.reply_text(ai_reply)

        # Ekstraksi insight di background, tidak menunda balasan
        conversation_for_insight = "\n".join([f"{e['role']}: {e['content']}" for e in history] + [f"user: {user_text}", f"assistant: {ai_reply}"])
        asyncio.create_task(asyncio.to_thread(extract_insight_from_chat, user_id, conversation_for_insight))
    except Exception as e:
        logging.error(f"AI error: {e}")
        await update.message.reply_text("Maaf, terjadi gangguan saat menghubungi AI. Coba lagi nanti.")


def main():
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("past", set_past))
    app.add_handler(CommandHandler("future", set_future))
    app.add_handler(CommandHandler("now", set_now))
    app.add_handler(CommandHandler("onboard", onboard))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("Bot sedang berjalan... Tekan Ctrl+C untuk berhenti.")
    app.run_polling()


if __name__ == "__main__":
    main()