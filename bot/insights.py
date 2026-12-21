import asyncio
import json
import logging

from .config import ai_client, AI_MODEL
from .storage import save_memory

INSIGHT_TAG = "[INSIGHT:"

# Prompt pendek untuk deteksi intent pengeluaran (hemat token)
EXPENSE_DETECT_PROMPT = """Deteksi apakah pesan user ini mencatat PENGELUARAN uang.
Contoh yang terdeteksi: "beli kopi 25rb", "tadi bayar makan 35k", "keluar 100000 buat bensin", "nyaordin gojek 50 ribu".
Contoh yang TIDAK: "beli ilmu", "mahal banget", "uang gue habis" (tanpa angka pengeluaran aktual).

Kalau terdeteksi, output JSON: {"amount": angka_rupiah, "item": "nama barang/jasa singkat", "category": "food|transport|shopping|bill|fun|other"}
Kalau tidak, output: {}
Hanya JSON, tanpa teks lain."""


async def detect_expense(user_text: str):
    """Deteksi pengeluaran dari chat natural. Return dict atau None."""
    try:
        response = ai_client.chat.completions.create(
            model=AI_MODEL,
            messages=[
                {"role": "system", "content": EXPENSE_DETECT_PROMPT},
                {"role": "user", "content": user_text},
            ],
            temperature=0.1,
            max_tokens=80,
        )
        content = (response.choices[0].message.content or "").strip()
        # Ambil bagian JSON saja kalau model menambah teks lain
        if "{" in content:
            content = content[content.index("{"):]
            content = content[: content.rindex("}") + 1]
        result = json.loads(content)
        if result.get("amount"):
            return result
    except Exception as e:
        logging.error(f"Detect expense error: {e}")
    return None


def parse_insight_block(insight_part: str, user_id: int, schedule_follow_up_fn):
    """Parse isi [INSIGHT: ...] lalu simpan memory & jadwalkan follow-up bila ada 'jeda'."""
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

        jeda_raw = fields.get("jeda", "").strip()
        if jeda_raw:
            try:
                jeda_days = max(2, min(3, int(jeda_raw)))
                schedule_follow_up_fn(user_id, insight_text[:80], jeda_days)
            except ValueError:
                pass
    except Exception as e:
        logging.error(f"Parse insight error: {e}")


def split_reply_and_insight(full_reply: str):
    """Pisahkan balasan AI dari blok [INSIGHT: ...] (bila ada)."""
    if full_reply is None:
        full_reply = ""
    if INSIGHT_TAG not in full_reply:
        return full_reply, None
    parts = full_reply.split(INSIGHT_TAG, 1)
    return parts[0].strip(), parts[1].rstrip("]")


def _extract_from_text(user_id: int, conversation_text: str):
    """Ekstrak insight via AI (dipakai untuk foto)."""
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


def extract_insight_background(user_id: int, conversation_text: str):
    """Jalankan ekstraksi insight di thread background agar tidak menunda balasan."""
    asyncio.create_task(asyncio.to_thread(_extract_from_text, user_id, conversation_text))
