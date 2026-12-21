import json
import logging
import random

from .config import ai_client, AI_MODEL
from .personas import set_custom_prompts, default_prompts_copy
from .storage import get_asked_questions, save_memory

# Batasan jumlah pertanyaan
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

FALLBACK_QUESTIONS = [
    "Apa satu hal yang paling menggerakkan hidup Anda saat ini?",
    "Ceritakan momen kekecewaan yang paling Anda ingat dan apa yang Anda pelajari darinya.",
    "Sebutkan satu kebiasaan yang Anda yakini akan mengubah hidup Anda di masa depan.",
]


def pick_first_question(user_id: int) -> str:
    """Q1 dipilih random dari seed pool, kecuali yang sudah pernah ditanya lintas sesi."""
    asked_before = get_asked_questions(user_id)
    available = [q for q in ONBOARDING_SEED_POOL if q not in asked_before]
    if not available:
        available = ONBOARDING_SEED_POOL
    return random.choice(available)


def generate_next_onboarding_question(user_id: int, qa_pairs: list, step: int) -> str:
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
        return FALLBACK_QUESTIONS[step % len(FALLBACK_QUESTIONS)]


def decide_onboarding_enough(answers: list) -> bool:
    """Tanya AI apakah jawaban sudah cukup untuk membangun persona."""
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
        return response.choices[0].message.content.strip().upper() == "CUKUP"
    except Exception as e:
        logging.error(f"Onboarding decision error: {e}")
        return True


def generate_persona_prompts(user_id: int, qa_pairs: list):
    """Gunakan AI untuk menyusun persona prompt berdasarkan jawaban onboarding."""
    riwayat = "\n".join([f"Q{i+1}: {q}\nJawaban: {a}" for i, (q, a) in enumerate(qa_pairs)])
    try:
        response = ai_client.chat.completions.create(
            model=AI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": 'Anda engine pembuatan persona AI. Berdasarkan jawaban onboarding pengguna, tuliskan 3 system prompt (Past You, Future You, Now) dalam bahasa Indonesia. Output JSON dengan kunci "past", "future", "now". Tanpa teks di luar JSON.',
                },
                {"role": "user", "content": riwayat},
            ],
            temperature=0.7,
            max_tokens=800,
        )
        set_custom_prompts(user_id, json.loads(response.choices[0].message.content))
    except Exception as e:
        logging.error(f"Generate persona error: {e}")
        set_custom_prompts(user_id, default_prompts_copy())


def save_onboarding_qa(user_id: int, question: str, answer: str):
    """Simpan jawaban onboarding + jadikan memory fondasi."""
    from .storage import save_onboarding_answer as _save
    _save(user_id, question, answer)
    save_memory(user_id, f"{question} -> {answer}", topic="onboarding", importance=3)
