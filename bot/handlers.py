import asyncio
import base64
import io
import logging
import random
from collections import Counter
from datetime import datetime, timezone, timedelta

from telegram import Update
from telegram.ext import ContextTypes

from .config import ai_client, AI_MODEL
from .personas import get_persona, set_persona, get_prompt
from .storage import (
    save_message, get_recent_history, get_top_memories,
    get_memories_since, search_memories, get_old_memories,
    list_memories_with_ids, delete_memory, get_all_memories_full,
)
from .onboarding import (
    ONBOARDING_MIN_Q,
    ONBOARDING_MAX_Q,
    pick_first_question,
    generate_next_onboarding_question,
    decide_onboarding_enough,
    generate_persona_prompts,
    save_onboarding_qa,
)
from .insights import split_reply_and_insight, parse_insight_block, extract_insight_background, detect_expense
from .scheduler import schedule_follow_up, save_capsule
from .storage import save_expense, get_expenses_since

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
        "*🧑‍🤝‍🧑 Persona ngobrol:*\n"
        "/past — ngobrol dengan versi diri 10 tahun lalu\n"
        "/future — ngobrol dengan versi diri 10 tahun depan\n"
        "/now — teman ngobrol pribadi (default)\n\n"
        "*📋 Refleksi diri:*\n"
        "/onboard — wawancara refleksi diri (pertanyaan selalu beda tiap sesi)\n"
        "/cancel — batalkan onboarding yang sedang berjalan\n\n"
        "*🧠 Ingatan bot:*\n"
        "/memory — lihat yang bot ingat tentang kamu\n"
        "/memory del <id> — hapus memory yang salah\n"
        "/export — ekspor semua memory jadi file teks\n\n"
        "*🔍 Menghayati & membandingkan:*\n"
        "/story — kronologi hidup dari semua catatanmu\n"
        "/contrast <topik> — bandingkan cara berpikir dulu vs sekarang\n"
        "   contoh: /contrast karir\n"
        "/recall — bot bawa balik satu momen lama\n"
        "/mood — ringkasan mood 30 hari terakhir\n\n"
        "*💰 Asisten:*\n"
        "/spend — ringkasan pengeluaran minggu/bulan\n"
        "/spend bulan — ringkasan 30 hari\n"
        "   catat otomatis: chat \"beli kopi 25rb\" → tercatat\n\n"
        "*🎁 Ekstra:*\n"
        "/capsule [pesan] [tanggal YYYY-MM-DD] — pesan terkunci sampai tanggal itu\n"
        "   contoh: /capsule semoga aku udah lulus ya, 2027-06-01\n\n"
        "*🕐 Otomatis (tanpa command):*\n"
        "• Check-in tiap malam jam acak 18-22\n"
        "• Follow-up topik yang kamu mulai (2-3 hari kemudian)\n"
        "• Laporan mingguan + backup tiap Minggu malam\n\n"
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


# ---------- /memory ----------

async def memory_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Lihat memory yang bot ingat, atau hapus: /memory del <id>"""
    user_id = update.effective_user.id
    args = context.args or []

    if args and args[0].lower() in ("del", "hapus"):
        if len(args) < 2 or not args[1].isdigit():
            await update.message.reply_text("Format: /memory del <nomor-id>\nLihat id-nya lewat /memory dulu ya.")
            return
        memory_id = int(args[1])
        delete_memory(user_id, memory_id)
        await update.message.reply_text(f"🗑️ Memory #{memory_id} dihapus. Bot tidak akan ingat itu lagi.")
        return

    mems = list_memories_with_ids(user_id, limit=20)
    if not mems:
        await update.message.reply_text("Belum ada memory tersimpan. Chat aja dulu, insight bakal tersimpan otomatis.")
        return
    lines = ["🧠 Yang aku ingat tentang kamu (20 terbaru):\n"]
    for m in mems:
        t = (m.get("created_at") or "")[:10]
        lines.append(f"#{m['id']} [{t}] {m.get('insight', '')}")
    lines.append("\nHapus yang salah: /memory del <id>")
    await update.message.reply_text("\n".join(lines))


# ---------- /export ----------

async def export_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kirim semua memory sebagai file teks (kepemilikan data)."""
    user_id = update.effective_user.id
    mems = get_all_memories_full(user_id)
    if not mems:
        await update.message.reply_text("Belum ada memory untuk diekspor.")
        return
    lines = [f"Memory Export — {datetime.now():%Y-%m-%d %H:%M} WIB", "=" * 40, ""]
    for m in mems:
        t = (m.get("created_at") or "")[:16].replace("T", " ")
        mood = f" | mood: {m['mood']}" if m.get("mood") else ""
        lines.append(f"[{t}] ({m.get('topic') or 'other'}, penting {m.get('importance', 1)}{mood})")
        lines.append(f"  {m.get('insight', '')}")
        lines.append("")
    buf = io.BytesIO("\n".join(lines).encode("utf-8"))
    filename = f"memory_export_{datetime.now():%Y%m%d_%H%M}.txt"
    await update.message.reply_document(document=buf, filename=filename)
    await update.message.reply_text(f"📤 {len(mems)} memory diekspor. Data ini milikmu.")


# ---------- /spend ----------

async def spend_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ringkasan pengeluaran. /spend (minggu) atau /spend bulan"""
    user_id = update.effective_user.id
    period = (context.args or ["minggu"])[0].lower()
    days = 30 if period in ("bulan", "month") else 7
    mems = get_expenses_since(user_id, days=days)
    if not mems:
        await update.message.reply_text(f"Belum ada catatan pengeluaran {period} ini. Chat aja natural: \"beli kopi 25rb\" — otomatis kecatat.")
        return
    total = sum(float(m.get("amount") or 0) for m in mems)
    by_cat = {}
    for m in mems:
        cat = m.get("category") or "other"
        by_cat[cat] = by_cat.get(cat, 0) + float(m.get("amount") or 0)
    lines = [f"💰 Pengeluaran {period} ini: Rp{total:,.0f}".replace(",", "."), ""]
    for cat, amt in sorted(by_cat.items(), key=lambda x: -x[1]):
        lines.append(f"• {cat}: Rp{amt:,.0f}".replace(",", "."))
    lines.append("")
    lines.append(f"{len(mems)} transaksi terakhir:")
    for m in mems[:5]:
        t = (m.get("created_at") or "")[:10]
        item = m.get("item") or "-"
        lines.append(f"• [{t}] {item} — Rp{float(m.get('amount') or 0):,.0f}".replace(",", "."))
    await update.message.reply_text("\n".join(lines))


# ---------- /story ----------

async def story_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kronologi hidup: timeline peristiwa penting dari memory."""
    user_id = update.effective_user.id
    mems = get_all_memories_full(user_id, limit=60)
    if not mems:
        await update.message.reply_text("Belum ada cerita yang bisa disusun. Chat dulu ya, biar ada bahan.")
        return
    catatan = "\n".join([f"- {(m.get('created_at') or '')[:10]}: {m.get('insight', '')}" for m in mems])
    persona = get_persona(user_id)
    try:
        await update.message.reply_text("📖 Menyusun kronologi...")
        response = ai_client.chat.completions.create(
            model=AI_MODEL,
            messages=[
                {"role": "system", "content": get_prompt(user_id, persona) + """
Tugasmu: susun KRONOLOGI HIDUP user dari catatan berikut secara naratif hangat.
Susun urut waktu, kelompokkan per babak kecil jika perlu, tunjukkan perjalanan/perubahan user.
Gunakan bahasa teman yang akrab, bukan laporan kering. Maksimal ~15 baris."""},
                {"role": "user", "content": f"Catatan tentang user (urut waktu):\n{catatan}\n\nSusun kronologinya."},
            ],
            temperature=0.7,
            max_tokens=500,
        )
        await update.message.reply_text(response.choices[0].message.content.strip())
    except Exception as e:
        logging.error(f"Story error: {e}")
        await update.message.reply_text("Gagal menyusun kronologi. Coba lagi ya.")


# ---------- /contrast ----------

async def contrast_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kontras otomatis: cara berpikir dulu vs sekarang untuk topik yang sama."""
    user_id = update.effective_user.id
    topic = " ".join(context.args or []).strip()
    if not topic:
        await update.message.reply_text("Format: /contrast <topik>\nContoh: /contrast karir")
        return
    old = search_memories(user_id, topic, limit=10)
    if not old:
        await update.message.reply_text(f"Belum ada catatan lama soal \"{topic}\". Chat soal itu dulu beberapa kali ya, nanti bisa dibandingkan.")
        return
    catatan_lama = "\n".join([f"- {(m.get('created_at') or '')[:10]}: {m.get('insight', '')}" for m in old])
    history = get_recent_history(user_id, limit=10)
    konteks_kini = "\n".join([f"{e['role']}: {e['content']}" for e in history])
    persona = get_persona(user_id)
    try:
        await update.message.reply_text(f"⚖️ Membandingkan \"{topic}\"...")
        response = ai_client.chat.completions.create(
            model=AI_MODEL,
            messages=[
                {"role": "system", "content": get_prompt(user_id, persona) + """
Tugasmu: bandingkan cara berpikir/perasaan user tentang topik ini DULU vs SEKARANG.
Tunjukkan perubahannya dengan jujur dan hangat. Kalau tidak berubah, bilang begitu juga.
Bahasa teman akrab, maksimal ~10 baris, jangan pakai tabel."""},
                {"role": "user", "content": f"Topik: {topic}\n\nCatatan lama:\n{catatan_lama}\n\nObrolan terkini:\n{konteks_kini}\n\nBuat perbandingannya."},
            ],
            temperature=0.7,
            max_tokens=400,
        )
        await update.message.reply_text(response.choices[0].message.content.strip())
    except Exception as e:
        logging.error(f"Contrast error: {e}")
        await update.message.reply_text("Gagal membuat perbandingan. Coba lagi ya.")


# ---------- /recall ----------

async def recall_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Bot bawa balik satu momen lama dan tanya kabarnya sekarang."""
    user_id = update.effective_user.id
    old = get_old_memories(user_id, min_days_old=7, limit=50)
    if not old:
        await update.message.reply_text("Belum ada momen lama yang bisa diingat. Semakin sering cerita, semakin banyak yang bisa kita hayati ulang.")
        return
    m = random.choice(old)
    momen = m.get("insight", "")
    tanggal = (m.get("created_at") or "")[:10]
    persona = get_persona(user_id)
    try:
        response = ai_client.chat.completions.create(
            model=AI_MODEL,
            messages=[
                {"role": "system", "content": get_prompt(user_id, persona)},
                {"role": "user", "content": f"Bawa balik momen ini dengan hangat dan tanya kabarnya sekarang (2-3 kalimat):\nMomen ({tanggal}): {momen}"},
            ],
            temperature=0.9,
            max_tokens=150,
        )
        await update.message.reply_text(response.choices[0].message.content.strip())
    except Exception as e:
        logging.error(f"Recall error: {e}")
        await update.message.reply_text(f"Ingat gak, sekitar {tanggal}? {momen}\n\nGimana kabarnya sekarang?")


# ---------- /mood ----------

async def mood_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ringkasan mood 30 hari terakhir."""
    user_id = update.effective_user.id
    mems = get_memories_since(user_id, days=30, limit=500)
    moods = [m.get("mood") for m in mems if m.get("mood")]
    if not moods:
        await update.message.reply_text("Belum ada data mood. Mood terdeteksi otomatis dari chat sehari-hari.")
        return
    counts = Counter(moods)
    total = len(moods)
    terbanyak = counts.most_common(3)
    terakhir = moods[:5]
    lines = [f"🌤️ Mood 30 hari terakhir ({total} catatan):\n"]
    for mood, n in terbanyak:
        bar = "█" * max(1, round(n / total * 10))
        lines.append(f"{mood}: {n}x {bar}")
    lines.append("\n5 terakhir: " + ", ".join(terakhir))
    # Deteksi pola sederhana: bandingkan 15 hari awal vs 15 hari akhir
    setengah = total // 2
    if setengah:
        awal, akhir = moods[setengah:], moods[:setengah]
        lines.append(f"\nPola: {len(awal)} catatan di 2 minggu awal, {len(akhir)} di 2 minggu terakhir.")
    await update.message.reply_text("\n".join(lines))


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

    # Mode asisten: deteksi pengeluaran dari chat natural (di thread background)
    expense_task = asyncio.create_task(asyncio.to_thread(detect_expense, user_text))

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

        # Mode asisten: kalau pesan tadi mengandung pengeluaran, catat & konfirmasi
        try:
            expense = await asyncio.wait_for(expense_task, timeout=15)
            if expense:
                save_expense(
                    user_id,
                    amount=float(expense.get("amount") or 0),
                    item=expense.get("item") or "",
                    category=expense.get("category") or "other",
                )
                item = expense.get("item") or "pengeluaran"
                await update.message.reply_text(
                    f"✅ Tercatat: {item} — Rp{float(expense.get('amount') or 0):,.0f}".replace(",", ".")
                    + "\nCek rangkumannya: /spend"
                )
        except Exception as e:
            logging.error(f"Expense detect error: {e}")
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
