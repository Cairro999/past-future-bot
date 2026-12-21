import base64
import logging
import random
from datetime import datetime, timezone, timedelta

from telegram import Update
from telegram.ext import ContextTypes

from .config import ai_client, AI_MODEL
from .personas import get_persona, set_persona, get_prompt
from .storage import save_message, get_recent_history, get_top_memories
from .onboarding import (
    ONBOARDING_MIN_Q,
    ONBOARDING_MAX_Q,
    pick_first_question,
    generate_next_onboarding_question,
    decide_onboarding_enough,
    generate_persona_prompts,
    save_onboarding_qa,
)
from .insights import split_reply_and_insight, parse_insight_block, extract_insight_background
from .scheduler import schedule_follow_up, save_capsule

# State onboarding di memori: user_id -> {"answers": [], "questions": [], "done": bool}
user_onboarding = {}


def cancel_onboarding(user_id: int) -> bool:
    """Batalkan onboarding kalau masih aktif. Return True kalau ada yang dibatalkan."""
    if user_id in user_onboarding:
        del user_onboarding[user_id]
        return True
    return False


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    cancel_onboarding(user_id)
    set_persona(user_id, "now")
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


async def set_past(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    cancel_onboarding(user_id)
    set_persona(user_id, "past")
    await update.message.reply_text("✅ Persona diubah ke: **Past You** (diri 10 tahun lalu)")


async def set_future(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    cancel_onboarding(user_id)
    set_persona(user_id, "future")
    await update.message.reply_text("✅ Persona diubah ke: **Future You** (diri 10 tahun depan)")


async def set_now(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    cancel_onboarding(user_id)
    set_persona(user_id, "now")
    await update.message.reply_text("✅ Persona diubah ke: **Now** (asisten pribadi)")


async def onboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    cancel_onboarding(user_id)  # mulai fresh kalau ada onboarding aktif
    first_q = pick_first_question(user_id)

    user_onboarding[user_id] = {"answers": [], "questions": [first_q], "done": False}
    await update.message.reply_text(
        "📋 Mulai onboarding refleksi diri.\n"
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


async def _handle_onboarding_reply(update: Update, user_text: str) -> bool:
    """Tangani jawaban onboarding. Return True jika pesan dikonsumsi oleh alur onboarding."""
    user_id = update.effective_user.id
    if user_id not in user_onboarding or user_onboarding[user_id]["done"]:
        return False

    state = user_onboarding[user_id]
    answers = state["answers"]
    questions = state["questions"]

    # Pasangkan jawaban dengan pertanyaan yang menanyakannya
    q_index = len(answers)
    current_q = questions[q_index] if q_index < len(questions) else "(pertanyaan hilang)"
    answers.append(user_text)
    save_onboarding_qa(user_id, current_q, user_text)

    qa_pairs = list(zip(questions, answers))
    step = len(answers)

    # Cek apakah cukup untuk berhenti (minimal ONBOARDING_MIN_Q dan AI bilang cukup)
    if step >= ONBOARDING_MIN_Q and (decide_onboarding_enough(answers) or step >= ONBOARDING_MAX_Q):
        del user_onboarding[user_id]
        generate_persona_prompts(user_id, qa_pairs)
        save_message(user_id, "system", "Onboarding selesai. Persona telah disesuaikan.")
        await update.message.reply_text(
            "✅ Onboarding selesai! Terima kasih telah berbagi tentang diri Anda.\n"
            "Persona Past You dan Future You sudah disesuaikan.\n"
            "Coba /past atau /future untuk ngobrol dengan versi diri yang baru."
        )
        return True

    # Lanjut pertanyaan berikutnya
    next_q = generate_next_onboarding_question(user_id, qa_pairs, step)
    questions.append(next_q)
    await update.message.reply_text(f"Pertanyaan {step+1}:\n{next_q}")
    return True


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_text = update.message.text

    # Jika user tengah onboarding, tangani jawaban onboarding
    if await _handle_onboarding_reply(update, user_text):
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

        ai_reply, insight_part = split_reply_and_insight(full_reply)
        if insight_part:
            parse_insight_block(insight_part, user_id, schedule_follow_up)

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
        photo = update.message.photo[-1]  # resolusi tertinggi
        file = await context.bot.get_file(photo.file_id)
        photo_bytes = await file.download_as_bytearray()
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

        extract_insight_background(
            user_id,
            f"user: [mengirim foto, caption: {caption}]\nassistant: {ai_reply}",
        )
    except Exception as e:
        logging.error(f"Photo error: {e}")
        await update.message.reply_text("Maaf, gagal membaca fotonya. Coba lagi ya.")
