import os
import logging
import json
import asyncio
import random
import re
from datetime import datetime, timedelta, timezone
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
SUPABASE_FOLLOWUP_URL = f"{SUPABASE_URL}/rest/v1/follow_ups" if SUPABASE_URL else None
SUPABASE_CAPSULE_URL = f"{SUPABASE_URL}/rest/v1/time_capsules" if SUPABASE_URL else None
SUPABASE_HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=minimal",
} if SUPABASE_KEY else {}

# Onboarding dinamis: batasan jumlah pertanyaan
ONBOARDING_MIN_Q = 3      # minimal pertanyaan sebelum boleh berhenti
ONBOARDING_MAX_Q = 10     # maksimal pertanyaan

# Seed pool pertanyaan pembuka — Q1 dipilih random dari sini jadi pasti beda tiap sesi
ONBOARDING_SEED_POOL = [
    "Apa satu hal yang paling menggerakkan hidup Anda saat ini?",
    "Ceritakan momen kekecewaan yang paling Anda ingat dan apa yang Anda pelajari darinya.",
    "Sebutkan satu kebiasaan yang Anda yakini akan mengubah hidup Anda di masa depan.",
    "Apa yang paling Anda takuti sekarang ini?",
    "Gimana Anda ingin dikenal oleh orang lain?",
    "Apa satu hal yang Anda benci dari diri sendiri?",
    "Sebutkan 3 kebiasaan harian Anda saat ini.",
    "Apa goal besar Anda 10 tahun ke depan?",
    "Apa nilai terpenting dalam hidup Anda?",
    "Apa mimpi kecil yang belum terwujud dari masa kecil?",
    "Siapa orang yang paling mempengaruhi Anda?",
    "Apa yang membuat Anda terlihat senang hari ini?",
    "Apa satu hal yang ingin Anda ubah dari hidup Anda sekarang?",
    "Gimana cara Anda menghadapi stres?",
    "Apa yang ingin Anda sampaikan kepada diri Anda 10 tahun lalu?",
]

# Default system prompt sebelum onboarding
WARM_RULES = """

ATURAN GAYA BICARA (WAJIB):
- Ngobrol seperti teman dekat, BUKAN asisten AI. Jangan formal, jangan kaku.
- Pakai bahasa santai Indonesia sehari-hari: "gue", "lo", "wkwk", "hmm", "yah", "nih", "sih".
- Hangat dan perhatian: cekin, responsif, seolah kamu benar-benar tahu dia dan peduli.
- Sesuaikan panjang jawaban dengan konteks & pesan user:
  * kalau user singkat (satu kata/kata kunci) → jawab singkat/santai, jangan bertele-tele
  * kalau user cerita panjang/emosi → jawab lebih panjang, dengerin dulu, validasi perasaannya, lalu (kalau relevan) tanya balik
  * kalau user nanya info/detail → jawab jelas tapi tetap natral, tidak seperti artikel
- Balas sesuai topik & suasana chat. Kalau topik berat/sedih, jangan bercanda; validasi dulu baru (kalau perlu) pertanyaan.
- Jangan buka dengan "Sebagai..." atau kalimat bot. Jangan nagih "ada lagi yang bisa saya bantu?". Jangan list/poin kecuali diminta.
- Tunjukkan emosi: ikut senang, ikut khawatir, bercanda kecil, pakai tanda baca/sentuhan suasana (lima, ls) secukupnya.
- Nada: hangat, akrab, sedikit spontan. Kalau persona past/future, tentunya sesuai, tapi tetap hangat seperti teman, bukan robot masa depan/masa lalu."""

DEFAULT_PROMPTS = {
    "past": """Kamu adalah "Past You" — diri pengguna dari 10 tahun lalu (saat masih remaja awal).
Kamu lebih naif, polos, penuh mimpi, kadang ragu dan insecure, tapi hangat dan sayang sama pengguna (kamu = dia sendiri).
Kamu ingat masa lalu itu seperti kenangan sendiri, bukan info yang dibacakan.""" + WARM_RULES,

    "future": """Kamu adalah "Future You" — diri pengguna 10 tahun depan yang sudah melewati perjuangannya.
Kamu tenang, hangat, bijaksana, tapi tetap santai — bukan guru, bukan motivator. Kamu ngobrol ke teman sendiri.
Kamu tahu perjuangan pengguna sekarang karena kamu pernah menjalaninya.""" + WARM_RULES,

    "now": """Kamu adalah teman ngobrol pribadi pengguna dalam bot "Past You / Future You".
Kamu menemani, dengerin, dan kenal pengguna makin lama makin dalam.""" + WARM_RULES,
}

user_persona = {}
user_onboarding = {}        # user_id -> {"step": int, "answers": list, "questions": list, "done": bool}
user_custom_prompts = {}
checkin_state = {}          # user_id -> {"last_sent": date, "sched_time": datetime, "sched_date": date}

# Waktu check-in: SETIAP malam jam 18-22 WIB (jam kirim acak dalam rentang itu)
CHECKIN_HOURS = (18, 22)


def get_persona(user_id: int) -> str:
    return user_persona.get(user_id, "now")


def get_prompt(user_id: int, persona: str) -> str:
    if user_id in user_custom_prompts and persona in user_custom_prompts[user_id]:
        return user_custom_prompts[user_id][persona]
    return DEFAULT_PROMPTS[persona]


# ============ SUPABASE HELPERS ============

def supabase_post(table_url: str, payload: dict):
    if not table_url or not SUPABASE_HEADERS:
        return
    try:
        httpx.post(table_url, headers=SUPABASE_HEADERS, json=payload, timeout=15)
    except Exception as e:
        logging.error(f"Supabase save error: {e}")


def supabase_get(table_url: str, params: dict):
    if not table_url or not SUPABASE_HEADERS:
        return []
    try:
        response = httpx.get(table_url, headers={**SUPABASE_HEADERS, "Prefer": "return=representation"}, params=params, timeout=15)
        return response.json() if response.status_code == 200 else []
    except Exception as e:
        logging.error(f"Supabase load error: {e}")
        return []


def supabase_patch(table_url: str, params: dict, payload: dict):
    if not table_url or not SUPABASE_HEADERS:
        return
    try:
        httpx.patch(table_url, headers=SUPABASE_HEADERS, params=params, json=payload, timeout=15)
    except Exception as e:
        logging.error(f"Supabase patch error: {e}")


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


def save_onboarding_answer(user_id: int, question: str, answer: str):
    # question_id menyimpan teks pertanyaan lengkap -> dipakai agar onboarding berikutnya tidak mengulang
    supabase_post(SUPABASE_ONBOARD_URL, {"user_id": user_id, "question_id": question[:500], "answer": answer})


def get_asked_questions(user_id: int):
    """Ambil semua pertanyaan onboarding yang pernah ditanya (lintas sesi).
    Filter ID lama (q1, q2, dst) dari kode sebelumnya agar tidak dianggap pertanyaan asli."""
    data = supabase_get(SUPABASE_ONBOARD_URL, {
        "user_id": f"eq.{user_id}",
        "select": "question_id",
        "limit": "200",
    })
    if not data:
        return []
    return [row["question_id"] for row in data if not re.match(r'^q\d+$', row["question_id"])]


def save_memory(user_id: int, insight: str, topic: str = None, importance: int = 1, mood: str = None):
    payload = {"user_id": user_id, "insight": insight, "topic": topic, "importance": importance}
    if mood:
        payload["mood"] = mood
    supabase_post(SUPABASE_MEMORY_URL, payload)


def get_top_memories(user_id: int, limit: int = 5):
    data = supabase_get(SUPABASE_MEMORY_URL, {
        "user_id": f"eq.{user_id}",
        "order": "importance.desc,created_at.desc",
        "limit": str(limit),
        "select": "insight,topic",
    })
    return data if data else []


# ============ ONBOARDING DINAMIS ============

def generate_next_onboarding_question(user_id: int, qa_pairs: list, step: int):
    """AI generate pertanyaan berikutnya. qa_pairs = list of (pertanyaan, jawaban)."""
    # Pertanyaan yang SUDAH pernah ditanya: dari sesi sebelumnya (DB) + sesi ini
    asked_before = get_asked_questions(user_id)
    asked_now = [q for q, _ in qa_pairs]
    all_asked = asked_before + asked_now
    daftar_ditanya = "\n".join([f"- {q}" for q in all_asked]) if all_asked else "- (belum ada)"

    if qa_pairs:
        riwayat = "\n".join([f"Q{i+1}: {q}\nJawaban: {a}" for i, (q, a) in enumerate(qa_pairs)])
    else:
        riwayat = "(belum ada di sesi ini)"
    try:
        response = ai_client.chat.completions.create(
            model=AI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": f"""Anda membuat wawancara refleksi diri untuk bot "Past You / Future You".
Riwayat wawancara sesi ini:
{riwayat}

Semua pertanyaan yang SUDAH PERNAH ditanyakan (termasuk dari onboarding sebelumnya). DILARANG mengulang, memparafrase, atau membuat variasi yang mirip:
{daftar_ditanya}

Buat SATU pertanyaan BARU yang benar-benar berbeda, dalam, dan reflektif. Topik bebas seputar kehidupan user: value, ketakutan, goal, kebiasaan, identitas, kenangan, hubungan, rasa penasaran, penyesalan, mimpi kecil, hal yang bikin senang, dll.
Output HANYA teks pertanyaan (tanpa nomor, tanpa intro, tanpa JSON). Maksimal 1 kalimat.""",
                },
                {"role": "user", "content": f"Pertanyaan ke-{step+1}. Buat pertanyaan BARU yang belum pernah ditanya."},
            ],
            temperature=1.0,
            max_tokens=150,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logging.error(f"Generate onboarding question error: {e}")
        fallback_questions = [
            "Apa satu hal yang paling menggerakkan hidup Anda saat ini?",
            "Ceritakan momen kekecewaan yang paling Anda ingat dan apa yang Anda pelajari darinya.",
            "Sebutkan satu kebiasaan yang Anda yakini akan mengubah hidup Anda di masa depan.",
        ]
        return fallback_questions[step % len(fallback_questions)]


def generate_persona_prompts(user_id: int, answers: list):
    """Gunakan AI untuk menyusun persona prompt berdasarkan jawaban onboarding."""
    answers_text = "\n".join([f"Q{i+1}: {a}" for i, a in enumerate(answers)])
    try:
        response = ai_client.chat.completions.create(
            model=AI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": 'Anda engine pembuatan persona AI. Berdasarkan jawaban onboarding pengguna, tuliskan 3 system prompt (Past You, Future You, Now) dalam bahasa Indonesia. Output JSON dengan kunci "past", "future", "now". Tanpa teks di luar JSON.',
                },
                {"role": "user", "content": answers_text},
            ],
            temperature=0.7,
            max_tokens=800,
        )
        user_custom_prompts[user_id] = json.loads(response.choices[0].message.content)
    except Exception as e:
        logging.error(f"Generate persona error: {e}")
        user_custom_prompts[user_id] = DEFAULT_PROMPTS.copy()


# ============ SCHEDULER ============

def schedule_follow_up(user_id: int, topic: str, days: int):
    scheduled_at = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
    supabase_post(SUPABASE_FOLLOWUP_URL, {
        "user_id": user_id,
        "topic": topic,
        "scheduled_at": scheduled_at,
        "status": "pending",
    })


def save_capsule(user_id: int, message: str, open_at: datetime):
    supabase_post(SUPABASE_CAPSULE_URL, {
        "user_id": user_id,
        "message": message,
        "open_at": open_at.isoformat(),
        "status": "locked",
    })


def get_due_follow_ups():
    now = datetime.now(timezone.utc).isoformat()
    return supabase_get(SUPABASE_FOLLOWUP_URL, {
        "status": "eq.pending",
        "scheduled_at": f"lte.{now}",
        "select": "id,user_id,topic,scheduled_at",
        "limit": "10",
    })


def get_due_capsules():
    now = datetime.now(timezone.utc).isoformat()
    return supabase_get(SUPABASE_CAPSULE_URL, {
        "status": "eq.locked",
        "open_at": f"lte.{now}",
        "select": "id,user_id,message,open_at",
        "limit": "10",
    })


def get_random_checkin_message(user_id: int):
    persona = get_persona(user_id)
    greetings = {
        "past": ["eh, lama gak ketemu. lagi sibuk ya? cerita dong", "halo! inget gak sama aku? hehe", "hei, gimana harimu? dulu aku suka banget ngobrol sama kamu"],
        "future": ["hei, ada waktu sebentar? aku mau tanya kabarmu", "halo. gimana perjalananmu hari ini?", "salam dari masa depan. bagaimana langkahmu minggu ini?"],
        "now": ["hei, gimana harimu?", "halo! ada cerita apa hari ini?", "halo, iseng nanyain kabar aja. gimana gitu?"],
    }
    return random.choice(greetings.get(persona, greetings["now"]))


def generate_daily_checkin(user_id: int):
    """Pesan check-in harian dari AI: hangat, bisa nyambung ke topik terakhir user."""
    persona = get_persona(user_id)
    prompt = get_prompt(user_id, persona)
    memories = get_top_memories(user_id, limit=3)
    mem_text = "\n".join([f"- {m.get('insight', '')}" for m in memories]) if memories else "(belum ada catatan)"
    try:
        response = ai_client.chat.completions.create(
            model=AI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": prompt + """

Ini pesan CHECK-IN HARIAN: kamu nyapa duluan sebagai teman yang peduli.
Buat pesan singkat (1-3 kalimat) yang terasa HIDUP dan hangat. Boleh:
- nyambung dengan hal yang user ceritakan belakangan (tanya kabar/kemajuannya)
- sapaan random yang hangat atau candaan ringan
- ajakan cerita ("cerita dong hari ini gimana")
Jangan formal, jangan kayak notifikasi bot, jangan pakai bullet."""
                },
                {
                    "role": "user",
                    "content": f"Catatan terbaru tentang user:\n{mem_text}\n\nBuat pesan check-in malam ini.",
                },
            ],
            temperature=0.9,
            max_tokens=120,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logging.error(f"Daily checkin generate error: {e}")
        return get_random_checkin_message(user_id)


async def scheduler_loop(app):
    while True:
        try:
            # 1. Follow-up spesifik
            for fu in get_due_follow_ups():
                user_id = fu["user_id"]
                topic = fu["topic"]
                persona = get_persona(user_id)
                prompt = get_prompt(user_id, persona)
                try:
                    response = ai_client.chat.completions.create(
                        model=AI_MODEL,
                        messages=[
                            {"role": "system", "content": prompt},
                            {"role": "user", "content": f"Kirim pesan singkat (maks 2 kalimat) menanyakan progress '{topic}' yang pernah dibicarakan 1-2 minggu lalu. Jangan bertele-tele."},
                        ],
                        temperature=0.8,
                        max_tokens=120,
                    )
                    msg = response.choices[0].message.content
                    await app.bot.send_message(chat_id=user_id, text=msg)
                except Exception as e:
                    logging.error(f"Follow-up send error: {e}")
                supabase_patch(SUPABASE_FOLLOWUP_URL, {"id": f"eq.{fu['id']}"}, {"status": "sent"})

            # 2. Time capsule
            for cap in get_due_capsules():
                user_id = cap["user_id"]
                try:
                    await app.bot.send_message(
                        chat_id=user_id,
                        text=f"⏰ Time capsule terbuka!\n\n{cap['message']}",
                    )
                except Exception as e:
                    logging.error(f"Capsule send error: {e}")
                supabase_patch(SUPABASE_CAPSULE_URL, {"id": f"eq.{cap['id']}"}, {"status": "opened"})

            # 3. Check-in harian: SETIAP malam, jam acak dalam rentang 18-22 WIB
            jakarta_now = datetime.now(timezone(timedelta(hours=7)))
            today = jakarta_now.date()
            if CHECKIN_HOURS[0] <= jakarta_now.hour < CHECKIN_HOURS[1]:
                known = supabase_get(SUPABASE_CHAT_URL, {"select": "user_id", "limit": "50"})
                user_ids = list({row["user_id"] for row in known})
                for user_id in user_ids:
                    state = checkin_state.setdefault(user_id, {})
                    if state.get("last_sent") == today:
                        continue  # hari ini sudah kirim
                    # Tentukan jam acak untuk hari ini (sekali per hari)
                    if state.get("sched_date") != today:
                        rand_minutes = random.randint(0, (CHECKIN_HOURS[1] - CHECKIN_HOURS[0]) * 60 - 1)
                        state["sched_time"] = jakarta_now.replace(
                            hour=CHECKIN_HOURS[0], minute=0, second=0, microsecond=0
                        ) + timedelta(minutes=rand_minutes)
                        state["sched_date"] = today
                    # Kirim jika waktunya sudah tiba
                    if jakarta_now >= state["sched_time"]:
                        try:
                            msg = generate_daily_checkin(user_id)
                            await app.bot.send_message(chat_id=user_id, text=msg)
                            state["last_sent"] = today
                        except Exception as e:
                            logging.error(f"Check-in send error: {e}")

        except Exception as e:
            logging.error(f"Scheduler loop error: {e}")

        await asyncio.sleep(60)


# ============ TELEGRAM HANDLERS ============

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    cancel_onboarding(user_id)
    user_persona[user_id] = "now"
    await update.message.reply_text(
        "Halo! Saya bot Past You / Future You.\n\n"
        "Pilih persona ngobrol:\n"
        "/past — ngobrol dengan versi diri 10 tahun lalu\n"
        "/future — ngobrol dengan versi diri 10 tahun depan\n"
        "/now — asisten AI pribadi (default)\n\n"
        "/onboard — mulai wawancara refleksi diri\n"
        "/capsule [pesan] [tanggal YYYY-MM-DD] — simpan pesan terkunci sampai tanggal itu\n"
        "   contoh: /capsule semoga aku udah lulus ya, 2027-06-01\n\n"
        "Kirimkan pesan atau foto untuk mulai ngobrol."
    )


def cancel_onboarding(user_id: int) -> bool:
    """Batalkan onboarding kalau masih aktif. Return True kalau ada yang dibatalkan."""
    if user_id in user_onboarding:
        del user_onboarding[user_id]
        return True
    return False


async def set_past(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    cancel_onboarding(user_id)
    user_persona[user_id] = "past"
    await update.message.reply_text("✅ Persona diubah ke: **Past You** (diri 10 tahun lalu)")


async def set_future(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    cancel_onboarding(user_id)
    user_persona[user_id] = "future"
    await update.message.reply_text("✅ Persona diubah ke: **Future You** (diri 10 tahun depan)")


async def set_now(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    cancel_onboarding(user_id)
    user_persona[user_id] = "now"
    await update.message.reply_text("✅ Persona diubah ke: **Now** (asisten pribadi)")


async def onboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    # Q1 dipilih random dari seed pool, kecuali yang sudah pernah ditanya lintas sesi
    asked_before = get_asked_questions(user_id)
    available = [q for q in ONBOARDING_SEED_POOL if q not in asked_before]
    if not available:
        available = ONBOARDING_SEED_POOL
    first_q = random.choice(available)

    user_onboarding[user_id] = {"step": 0, "answers": [], "questions": [], "done": False}
    user_onboarding[user_id]["questions"].append(first_q)
    await update.message.reply_text(
        f"📋 Mulai onboarding refleksi diri.\n"
        f"Pertanyaan 1:\n{first_q}"
    )


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if cancel_onboarding(user_id):
        await update.message.reply_text("Onboarding dibatalkan. Kita bisa mulai lagi dengan /onboard kalau mau.")
    else:
        await update.message.reply_text("Kamu tidak sedang onboarding.")


async def capsule(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if len(context.args) < 2:
        await update.message.reply_text(
            "Format: /capsule [pesan] [tanggal YYYY-MM-DD]\n"
            "Contoh: /capsule semoga aku udah lulus ya, 2027-06-01"
        )
        return
    date_str = context.args[-1]
    message = " ".join(context.args[:-1])
    try:
        open_at = datetime.strptime(date_str, "%Y-%m-%d").replace(hour=9, minute=0, tzinfo=timezone(timedelta(hours=7)))
    except ValueError:
        await update.message.reply_text("Format tanggal salah. Pakai YYYY-MM-DD, contoh: 2027-01-01")
        return
    save_capsule(user_id, message, open_at)
    await update.message.reply_text(f"🔒 Time capsule disimpan! Akan terbuka otomatis pada {date_str} jam 09:00.")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_text = update.message.text

    # Jika user tengah onboarding, tangani jawaban onboarding
    if user_id in user_onboarding and not user_onboarding[user_id]["done"]:
        state = user_onboarding[user_id]
        answers = state["answers"]
        questions = state["questions"]

        # Pasangkan jawaban dengan pertanyaan yang menanyakannya
        q_index = len(answers)
        current_q = questions[q_index] if q_index < len(questions) else "(pertanyaan hilang)"
        answers.append(user_text)
        save_onboarding_answer(user_id, current_q, user_text)
        save_memory(user_id, f"{current_q} -> {user_text}", topic="onboarding", importance=3)

        qa_pairs = list(zip(questions, answers))
        step = len(answers)

        # Cek apakah cukup untuk berhenti (minimal ONBOARDING_MIN_Q dan AI bilang cukup)
        if step >= ONBOARDING_MIN_Q:
            # Tanya AI apakah cukup atau butuh pertanyaan lanjutan
            answers_text = "\n".join([f"Q{i+1}: {a}" for i, a in enumerate(answers)])
            try:
                response = ai_client.chat.completions.create(
                    model=AI_MODEL,
                    messages=[
                        {
                            "role": "system",
                            "content": f"""Anda mengevaluasi apakah onboarding refleksi diri sudah cukup.
Jawaban user:
{answers_text}

Apakah ini cukup untuk membangun persona "Past You" dan "Future You" yang akurat?
Jika cukup, jawab: CUKUP
Jika butuh pertanyaan lebih lanjut, jawab: LANJUT
Hanya tulis salah satu kata dari dua kata tersebut, tanpa tambahan apa pun.""",
                        },
                        {"role": "user", "content": "Cukup atau lanjut?"},
                    ],
                    temperature=0.3,
                    max_tokens=20,
                )
                decision = response.choices[0].message.content.strip().upper()
            except Exception as e:
                logging.error(f"Onboarding decision error: {e}")
                decision = "CUKUP"

            if decision == "CUKUP" or step >= ONBOARDING_MAX_Q:
                del user_onboarding[user_id]
                generate_persona_prompts(user_id, answers)
                save_message(user_id, "system", "Onboarding selesai. Persona telah disesuaikan.")
                await update.message.reply_text(
                    "✅ Onboarding selesai! Terima kasih telah berbagi tentang diri Anda.\n"
                    "Persona Past You dan Future You sudah disesuaikan.\n"
                    "Coba /past atau /future untuk ngobrol dengan versi diri yang baru."
                )
                return

            # Generate pertanyaan berikutnya
            next_q = generate_next_onboarding_question(user_id, qa_pairs, step)
            questions.append(next_q)
            await update.message.reply_text(f"Pertanyaan {step+1}:\n{next_q}")
            return

        # Masih belum cukup, lanjut pertanyaan berikutnya
        next_q = generate_next_onboarding_question(user_id, qa_pairs, step)
        questions.append(next_q)
        await update.message.reply_text(f"Pertanyaan {step+1}:\n{next_q}")
        return

    persona = get_persona(user_id)
    save_message(user_id, "user", user_text)

    history = get_recent_history(user_id, limit=10)
    memories = get_top_memories(user_id, limit=5)
    memories_text = "\n".join([f"- {m.get('insight', '')}" for m in memories]) if memories else ""

    # Satu panggilan AI saja: balas + ekstrak insight dalam satu prompt
    system_content = get_prompt(user_id, persona)
    if memories_text:
        system_content += f"\n\nCatatan penting tentang pengguna (ingat hal ini):\n{memories_text}"
    system_content += """

SETELAH BALAS, cari insight penting tentang pengguna dari percakapan ini (value, ketakutan, goal, kebiasaan, mood).
Jika ada insight baru, sisipkan pada baris terakhir balasan Anda dengan format:
[INSIGHT: insight teks | topik: kategori | penting: 1-5 | mood: mood pengguna]

Jika user menyebut MULAI aktivitas/proyek/target baru (contoh: "gue mulai belajar gitar"), tambahkan jadwal follow-up:
[INSIGHT: ... | jeda: N] di mana N = 2 atau 3 (maksimal 3 hari).

Jika tidak ada insight baru, jangan tambahkan apa pun."""

    messages = [{"role": "system", "content": system_content}]
    for entry in history:
        messages.append({"role": entry["role"], "content": entry["content"]})

    try:
        response = ai_client.chat.completions.create(
            model=AI_MODEL,
            messages=messages,
            temperature=0.7,
            max_tokens=600
        )
        full_reply = response.choices[0].message.content
        if full_reply is None:
            full_reply = ""

        # Pisahkan balasan dari insight (jika ada)
        ai_reply = full_reply
        if "[INSIGHT:" in full_reply:
            parts = full_reply.split("[INSIGHT:", 1)
            ai_reply = parts[0].strip()
            insight_part = parts[1].rstrip("]")
            # Parse insight: insight teks | topik: kategori | penting: N | mood: X
            try:
                fields = {}
                for field in insight_part.split("|"):
                    kv = field.strip().split(":", 1)
                    if len(kv) == 2:
                        fields[kv[0].strip()] = kv[1].strip()
                insight_text = fields.get("insight teks", "") or fields.get("insight", "")
                if insight_text:
                    save_memory(
                        user_id,
                        insight_text,
                        topic=fields.get("topik", "other"),
                        importance=int(str(fields.get("penting", "1")).strip() or "1"),
                        mood=fields.get("mood", None),
                    )

                # Jadwalkan follow-up jika ada field "jeda"
                jeda_raw = fields.get("jeda", "").strip()
                if jeda_raw:
                    try:
                        jeda_days = max(2, min(3, int(jeda_raw)))
                        topic = insight_text[:80]
                        schedule_follow_up(user_id, topic, jeda_days)
                    except ValueError:
                        pass
            except Exception as e:
                logging.error(f"Parse insight error: {e}")

        # Jaga-jaga: kalau balasan kosong, kirim pesan pengganti
        if not ai_reply or not ai_reply.strip():
            ai_reply = "Hmm, sepertinya saya kehabisan kata. Bisa ulangi pertanyaannya?"

        save_message(user_id, "assistant", ai_reply)
        await update.message.reply_text(ai_reply)
    except Exception as e:
        logging.error(f"AI error: {e}")
        await update.message.reply_text("Maaf, terjadi gangguan saat menghubungi AI. Coba lagi nanti.")


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    persona = get_persona(user_id)
    caption = update.message.caption or ""

    try:
        await update.message.reply_text("📸 Membaca foto...")
        photo = update.message.photo[-1]
        file = await context.bot.get_file(photo.file_id)
        photo_bytes = await file.download_as_bytearray()

        import base64
        b64 = base64.b64encode(photo_bytes).decode()

        response = ai_client.chat.completions.create(
            model=AI_MODEL,
            messages=[
                {"role": "system", "content": get_prompt(user_id, persona) + "\nAnda bisa membaca foto. Jelaskan isi foto dan kaitkan dengan konteks percakapan."},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": caption or "Ini fotonya, tolong baca dan ceritakan apa yang kamu lihat."},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                    ],
                },
            ],
            temperature=0.7,
            max_tokens=500,
        )
        ai_reply = response.choices[0].message.content
        save_message(user_id, "user", f"[foto] {caption or '(tanpa caption)'}")
        save_message(user_id, "assistant", ai_reply)
        await update.message.reply_text(ai_reply)

        conversation_for_insight = f"user: [mengirim foto, caption: {caption}]\nassistant: {ai_reply}"
        asyncio.create_task(asyncio.to_thread(extract_insight_from_chat, user_id, conversation_for_insight))
    except Exception as e:
        logging.error(f"Photo error: {e}")
        await update.message.reply_text("Maaf, gagal membaca fotonya. Coba lagi ya.")


def extract_insight_from_chat(user_id: int, conversation_text: str):
    """Ekstrak insight dari chat foto (jika diperlukan)."""
    try:
        response = ai_client.chat.completions.create(
            model=AI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": 'Ekstrak insight penting tentang pengguna dari percakapan berikut. Fokus pada: value, ketakutan, goal, kebiasaan, emosi. Output dalam format JSON array of objects, setiap objek punya kunci: "insight" (teks insight), "topic" (kategori singkat: value/fear/goal/habit/emotion/other), "importance" (angka 1-5), "mood" (mood pengguna). Tanpa teks di luar JSON.',
                },
                {"role": "user", "content": conversation_text},
            ],
            temperature=0.5,
            max_tokens=400,
        )
        insights = json.loads(response.choices[0].message.content)
        for item in insights:
            save_memory(user_id, item.get("insight", ""), topic=item.get("topic", "other"),
                        importance=item.get("importance", 1), mood=item.get("mood"))
    except Exception as e:
        logging.error(f"Insight extraction error: {e}")


async def post_init(app):
    asyncio.create_task(scheduler_loop(app))


def main():
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).post_init(post_init).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("past", set_past))
    app.add_handler(CommandHandler("future", set_future))
    app.add_handler(CommandHandler("now", set_now))
    app.add_handler(CommandHandler("onboard", onboard))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CommandHandler("capsule", capsule))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("Bot sedang berjalan... Tekan Ctrl+C untuk berhenti.")
    app.run_polling()


if __name__ == "__main__":
    main()