import json
import logging
import random

from .config import ai_client, AI_MODEL
from .personas import set_custom_prompts, default_prompts_copy
from .storage import get_asked_questions, save_memory

# Batasan jumlah pertanyaan
ONBOARDING_MIN_Q = 3      # minimal pertanyaan sebelum boleh berhenti
ONBOARDING_MAX_Q = 10     # maksimal pertanyaan per sesi

# Pool besar pertanyaan pembuka (dipilih acak, tidak mengulang sampai pool habis)
ONBOARDING_SEED_POOL = [
    # nilai & prinsip
    "Apa satu hal yang paling menggerakkan hidup Anda saat ini?",
    "Apa nilai terpenting dalam hidup Anda?",
    "Kalau harus pilih antara dipercaya atau disukai orang, mana yang Anda pilih?",
    "Kapan terakhir kali Anda merasa bangga pada diri sendiri, dan kenapa?",
    "Apa prinsip yang tidak akan Anda langgar apa pun yang terjadi?",
    "Hal baik apa yang pernah Anda lakukan tapi tidak ada yang tahu?",
    "Apa yang membuat Anda marah paling cepat?",
    "Keputusan apa yang paling sulit Anda ambil belakangan ini?",
    # ketakutan & keraguan
    "Apa yang paling Anda takuti sekarang ini?",
    "Apa satu hal yang Anda benci dari diri sendiri?",
    "Apa yang membuat Anda ragu pada diri sendiri belakangan?",
    "Kalau gagal total pada satu hal, hal apa yang paling menakutkan untuk gagal?",
    "Apa yang membuat Anda merasa belum cukup?",
    "Kapan Anda terakhir merasa benar-benar cemas, dan soal apa?",
    "Apa ketakutan yang dulu besar tapi sekarang sudah menyusut?",
    # goal & masa depan
    "Apa goal besar Anda 10 tahun ke depan?",
    "Sebutkan satu kebiasaan yang Anda yakini akan mengubah hidup Anda di masa depan.",
    "Satu tahun ke depan, Anda ingin jadi orang seperti apa?",
    "Kalau semua hambatan hilang, apa hal pertama yang akan Anda mulai?",
    "Apa target yang sebenarnya Anda tunda-tunda belakangan?",
    "Bagaimana versi sukses hidup Anda menurut Anda sendiri, bukan versi orang lain?",
    "Apa satu skill yang ingin Anda kuasai tahun depan?",
    "Kapan Anda ingin bisa 'pensyun' dari hal apa?",
    # kebiasaan & keseharian
    "Sebutkan 3 kebiasaan harian Anda saat ini.",
    "Jam berapa biasanya Anda tidur, dan kenapa begitu?",
    "Apa kebiasaan kecil yang diam-diam bikin hidup Anda lebih baik?",
    "Apa kebiasaan yang tahu buruk tapi sulit dilepas?",
    "Bagaimana biasanya Anda menghabiskan akhir pekan?",
    "Apa ritual kecil sebelum mulai kerja/belajar yang Anda punya?",
    # identitas & memahami diri
    "Gimana Anda ingin dikenal oleh orang lain?",
    "Kalau teman terdekat menjelaskan Anda dalam 3 kata, kata apa yang mereka pakai?",
    "Apa bagian diri Anda yang jarang Anda tunjukkan ke orang lain?",
    "Dalam situasi apa Anda merasa paling 'jadi diri sendiri'?",
    "Apa peran yang sering Anda mainkan di depan orang (dan kapan Anda berhenti berperan)?",
    "Apa yang membuat Anda merasa 'ini benar-benar gue'?",
    "Kalau bisa tukar satu hal tentang diri Anda, apa yang mau ditukar?",
    # kenangan & masa kecil
    "Apa mimpi kecil yang belum terwujud dari masa kecil?",
    "Kenangan masa kecil apa yang paling membentuk Anda sekarang?",
    "Apa yang ingin Anda sampaikan kepada diri Anda 10 tahun lalu?",
    "Dulu, saat kecil, Anda ingin jadi apa — dan kenapa berubah?",
    "Suara/lagu/tempat apa yang langsung bikin Anda bernostalgia?",
    "Pelajaran hidup pahit apa yang paling membentuk cara Anda sekarang?",
    # hubungan & orang lain
    "Siapa orang yang paling mempengaruhi Anda?",
    "Siapa yang paling memahami Anda, dan apa yang membuat mereka paham?",
    "Hubungan macam apa yang paling ingin Anda rawat tahun ini?",
    "Apa yang sulit Anda katakan ke orang yang Anda sayang?",
    "Kalau ada teman yang butuh bantuan jam 2 pagi, siapa yang akan Anda telepon?",
    "Apa yang membuat Anda merasa diperhatikan oleh orang lain?",
    "Konflik apa yang sebenarnya masih Anda bawa sampai sekarang?",
    # kerja/belajar & ambisi
    "Apa yang bikin Anda memilih jalur kuliah/bidang yang sekarang?",
    "Bagaimana Anda biasanya menghadapi tenggat waktu?",
    "Kapan Anda merasa paling 'nyala' saat bekerja/belajar?",
    "Apa yang membuat Anda malas — dan apa yang justru bikin Anda semangat?",
    "Pengakuan apa yang selama ini Anda simpan soal studi/kerja Anda?",
    # kesenangan & hal kecil
    "Apa yang membuat Anda terlihat senang hari ini?",
    "Hal kecil apa yang minggu ini bikin Anda senyum sendiri?",
    "Apa hiburan favorit Anda kalau hari terasa berat?",
    "Kalau besok libur tanpa tanggung jawab, rencananya apa?",
    "Makanan/tempat/kegiatan apa yang rasanya seperti 'rumah' buat Anda?",
    # penyesalan & keberanian
    "Penyesalan terbesar Anda sampai sekarang apa?",
    "Keberanian macam apa yang paling ingin Anda miliki?",
    "Apa hal yang selama ini ingin Anda bilang 'ya' tapi selalu Anda tolak?",
    "Kalau umur Anda tinggal satu tahun, apa yang akan Anda ubah mulai besok?",
    "Apa yang membuat Anda menunda hal yang penting?",
    # stres & pemulihan
    "Gimana cara Anda menghadapi stres?",
    "Kapan Anda terakhir merasa benar-benar istirahat (bukan cuma tidur)?",
    "Apa tanda-tanda yang menunjukkan Anda sedang hampir 'habis'?",
    "Apa yang biasanya Anda lakukan untuk bangkit setelah hari yang buruk?",
    # imajinasi & refleksi ringan
    "Kalau hidup Anda difilmkan, judulnya apa dan kenapa?",
    "Kata-kata apa yang ingin terdengar dari seseorang saat ini?",
    "Kalau Anda bisa bertanya satu hal ke diri Anda 10 tahun depan, apa pertanyaannya?",
    "Apa hal absurd yang diam-diam Anda ingin coba?",
    "Kalau hari ini adalah judul bab dalam buku hidup Anda, bab itu namanya apa?",
    # uang & kemandirian
    "Bagaimana perasaan Anda soal uang belakangan ini?",
    "Apa yang membuat Anda merasa aman secara finansial?",
    "Kelapa apa yang paling ingin Anda 'panen' dari kerja keras Anda?",
    # tempat & suasana
    "Tempat macam apa yang membuat Anda merasa paling tenang?",
    "Apa yang Anda pikirkan paling sering di tengah malam?",
    "Suasana hati Anda belakangan ini cenderung ke mana — naik, turun, atau datar?",
    # ekspektasi & pembanding
    "Dari siapa atau apa yang paling sering Anda merasa dibandingkan?",
    "Standar macam apa yang sebenarnya bukan milik Anda tapi Anda bawa-bebani?",
    "Apa yang ingin Anda buang dari kepikiran Anda hari ini?",
    # masa depan jangka dekat
    "Apa satu hal yang ingin selesai dalam sebulan ke depan?",
    "Kalau minggu ini versi Anda yang lebih baik, hal apa yang dia lakukan beda?",
    # kejujuran & rahasia
    "Rahasia kecil apa yang belum pernah Anda ceritakan ke siapa pun?",
    "Ke mana Anda biasanya pergi (atau 'pergi' dalam pikiran) saat ingin sendirian?",
    # makna
    "Apa yang membuat hidup terasa bermakna buat Anda saat ini?",
    "Kapan Anda terakhir merasa 'terima kasih sudah bertahan'?",
    "Anda ingin dikenang sebagai orang yang seperti apa?",
    "Apa yang lebih berat menurut Anda: menyesal yang sudah dilakukan, atau yang tak pernah dicoba?",
    # kecepatan hidup
    "Terlalu cepat atau terlalu lambat — hidup Anda sekarang terasa seperti mana?",
    "Apa yang membuat Anda menahan diri dari bergerak lebih jauh?",
    "Kalau ada satu pintu yang terbuka sekarang, pintu apa yang paling Anda harapkan?",
    # belajar & pertumbuhan
    "Pelajaran apa yang minggu ini Anda dapat dari kejadian kecil?",
    "Versi Anda yang mana yang paling Anda hargai: yang pernah gagal atau yang pernah nyerah lalu bangkit?",
    "Apa yang sedang Anda pelajari tentang diri Anda belakangan?",
    "Kapan terakhir Anda merasa 'akhirnya paham' soal sesuatu, dan soal apa?",
    "Apa yang dulu Anda yakini keras tapi sekarang Anda ragukan?",
    "Siapa versi diri Anda yang paling ingin Anda temui 5 tahun lagi?",
    "Apa satu keputusan kecil yang diam-diam mengubah arah hidup Anda?",
]

FALLBACK_QUESTIONS = [
    "Apa satu hal yang paling menggerakkan hidup Anda saat ini?",
    "Ceritakan momen kekecewaan yang paling Anda ingat dan apa yang Anda pelajari darinya.",
    "Sebutkan satu kebiasaan yang Anda yakini akan mengubah hidup Anda di masa depan.",
]


def pick_first_question(user_id: int) -> str:
    """Q1 dipilih random dari seed pool.
    Pertanyaan yang sudah pernah ditanya (lintas sesi) TIDAK dipilih lagi
    sampai seluruh pool habis (semua sudah keluar), baru di-reset."""
    asked_before = get_asked_questions(user_id)
    available = [q for q in ONBOARDING_SEED_POOL if q not in asked_before]
    if not available:
        # Seluruh pool sudah pernah keluar -> reset, boleh mulai mengulang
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
    sisa_pool = len(ONBOARDING_SEED_POOL) - len(all_asked)
    try:
        response = ai_client.chat.completions.create(
            model=AI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": f"""Anda membuat wawancara refleksi diri untuk bot "Past You / Future You".
Riwayat wawancara sesi ini:
{riwayat}

Semua pertanyaan yang SUDAH PERNAH ditanyakan (termasuk dari onboarding sebelumnya). DILARANG KERAS mengulang, memparafrase, atau membuat variasi yang mirip dari daftar ini:
{daftar_ditanya}

Masih ada sekitar {sisa_pool} topik berbeda yang belum disentuh. Buat SATU pertanyaan BARU yang benar-benar berbeda, dalam, dan reflektif — pilih topik yang jauh dari semua pertanyaan di daftar. Topik bebas: value, ketakutan, goal, kebiasaan, identitas, kenangan masa kecil, hubungan, penyesalan, keberanian, stres, hal kecil yang membahagiakan, uang, makna hidup, dll.
Output HANYA teks pertanyaan (tanpa nomor, tanpa intro, tanpa JSON). Maksimal 1 kalimat.""",
                },
                {"role": "user", "content": f"Pertanyaan ke-{step+1}. Buat pertanyaan BARU dengan topik yang belum disentuh sama sekali."},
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
