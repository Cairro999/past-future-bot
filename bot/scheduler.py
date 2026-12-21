import asyncio
import logging
import random
from datetime import datetime, timedelta, timezone

from .config import ai_client, AI_MODEL, SUPABASE_FOLLOWUP_URL, SUPABASE_CAPSULE_URL
from .personas import get_persona, get_prompt
from .storage import (
    supabase_post,
    get_due_follow_ups,
    mark_follow_up_sent,
    get_due_capsules,
    mark_capsule_opened,
    get_top_memories,
    get_known_user_ids,
)

# Waktu check-in: SETIAP malam jam 18-22 WIB (jam kirim acak dalam rentang itu)
CHECKIN_HOURS = (18, 22)
# State check-in harian di memori: user_id -> {"last_sent": date, "sched_time": datetime, "sched_date": date}
checkin_state = {}


def schedule_follow_up(user_id: int, topic: str, days: int):
    scheduled_at = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
    supabase_post(
        SUPABASE_FOLLOWUP_URL,
        {"user_id": user_id, "topic": topic, "scheduled_at": scheduled_at, "status": "pending"},
    )


def save_capsule(user_id: int, message: str, open_at: datetime):
    supabase_post(
        SUPABASE_CAPSULE_URL,
        {"user_id": user_id, "message": message, "open_at": open_at.isoformat(), "status": "locked"},
    )


def _fallback_checkin(user_id: int) -> str:
    persona = get_persona(user_id)
    greetings = {
        "past": ["eh, lama gak ketemu. lagi sibuk ya? cerita dong", "halo! inget gak sama aku? hehe", "hei, gimana harimu? dulu aku suka banget ngobrol sama kamu"],
        "future": ["hei, ada waktu sebentar? aku mau tanya kabarmu", "halo. gimana perjalananmu hari ini?", "salam dari masa depan. bagaimana langkahmu minggu ini?"],
        "now": ["hei, gimana harimu?", "halo! ada cerita apa hari ini?", "halo, iseng nanyain kabar aja. gimana gitu?"],
    }
    return random.choice(greetings.get(persona, greetings["now"]))


def generate_daily_checkin(user_id: int) -> str:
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
        return _fallback_checkin(user_id)


async def scheduler_loop(app):
    while True:
        try:
            now_iso = datetime.now(timezone.utc).isoformat()

            # 1. Follow-up spesifik
            for fu in get_due_follow_ups(now_iso):
                user_id = fu["user_id"]
                topic = fu["topic"]
                prompt = get_prompt(user_id, get_persona(user_id))
                try:
                    response = ai_client.chat.completions.create(
                        model=AI_MODEL,
                        messages=[
                            {"role": "system", "content": prompt},
                            {"role": "user", "content": f"Kirim pesan singkat (maks 2 kalimat) menanyakan progress '{topic}' yang pernah dibicarakan beberapa hari lalu. Jangan bertele-tele."},
                        ],
                        temperature=0.8,
                        max_tokens=120,
                    )
                    msg = response.choices[0].message.content
                    await app.bot.send_message(chat_id=user_id, text=msg)
                except Exception as e:
                    logging.error(f"Follow-up send error: {e}")
                mark_follow_up_sent(fu["id"])

            # 2. Time capsule
            for cap in get_due_capsules(now_iso):
                user_id = cap["user_id"]
                try:
                    await app.bot.send_message(
                        chat_id=user_id,
                        text=f"⏰ Time capsule terbuka!\n\n{cap['message']}",
                    )
                except Exception as e:
                    logging.error(f"Capsule send error: {e}")
                mark_capsule_opened(cap["id"])

            # 3. Check-in harian: SETIAP malam, jam acak dalam rentang 18-22 WIB
            jakarta_now = datetime.now(timezone(timedelta(hours=7)))
            today = jakarta_now.date()
            if CHECKIN_HOURS[0] <= jakarta_now.hour < CHECKIN_HOURS[1]:
                for user_id in get_known_user_ids():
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
