# Project: Bot Telegram "Past You / Future You" dengan AI

**Tanggal diskusi:** 20 Desember 2026
**Status:** Tahap perencanaan / brainstorming — belum mulai coding

---

## DAFTAR ISI

1. [Latar Belakang & Konteks Personal](#1-latar-belakang--konteks-personal)
2. [Ide-Ide Bot Telegram yang Dibahas](#2-ide-ide-bot-telegram-yang-dibahas)
3. [Konsep Utama Project: Past You / Future You](#3-konsep-utama-project-past-you--future-you)
4. [Pertanyaan Dasar: Perlu Server Nggak?](#4-pertanyaan-dasar-perlu-server-nggak)
5. [Perbedaan Bot dengan AI vs Tanpa AI](#5-perbedaan-bot-dengan-ai-vs-tanpa-ai)
6. [Soal AI Provider & Model yang Dipakai](#6-soal-ai-provider--model-yang-dipakai)
7. [Konsep "Bot Belajar Tentang User" — Cara Kerja Sebenarnya](#7-konsep-bot-belajar-tentang-user--cara-kerja-sebenarnya)
8. [Pilihan Hosting/Server — Perbandingan Lengkap](#8-pilihan-hostingserver--perbandingan-lengkap)
9. [Polling vs Webhook — Penjelasan Detail](#9-polling-vs-webhook--penjelasan-detail)
10. [Fitur "Bot Ngechat Duluan" — Scheduler](#10-fitur-bot-ngechat-duluan--scheduler)
11. [ARSITEKTUR LENGKAP PROJECT](#11-arsitektur-lengkap-project)
12. [Keputusan yang Sudah Diambil](#12-keputusan-yang-sudah-diambil)
13. [Hal yang Masih Perlu Diputuskan](#13-hal-yang-masih-perlu-diputuskan)
14. [Langkah Selanjutnya](#14-langkah-selanjutnya)

---

## 1. LATAR BELAKANG & KONTEKS PERSONAL

Diskusi ini dimulai dari obrolan santai soal ide-ide bot Telegram untuk belajar, lalu berkembang jadi project yang lebih personal dan bermakna.

Konteks pribadi yang disampaikan:
- Usia 22 tahun, per Desember 2026
- Masih kuliah (belum lulus/belum kerja penuh waktu)
- Merasa "belum ada apa-apanya" dibanding teman-teman yang sudah kerja duluan (karena tidak kuliah)
- Ada perasaan tertinggal secara materi dibanding teman sebaya yang sudah punya penghasilan sendiri

Catatan reflektif dari diskusi: perasaan ini wajar, tapi bukan berarti "ketinggalan" — itu beda jalur. Yang kerja duluan dapat pengalaman dan uang lebih dulu, yang masih kuliah sedang menyusun fondasi yang hasilnya baru terlihat belakangan. Keduanya valid, waktu panennya beda.

Momen ini jadi pemicu ide: membuat bot yang bisa jadi tempat "ngobrol" dengan versi diri sendiri di masa lalu dan/atau masa depan, sebagai bentuk refleksi diri jangka panjang.

---

## 2. IDE-IDE BOT TELEGRAM YANG DIBAHAS

### Babak pertama — ide level pemula/menengah (dianggap terlalu biasa):
- Bot echo/command dasar
- Bot pengingat (reminder)
- Bot kalkulator/konversi
- Bot quote/fakta random
- Bot to-do list / catatan
- Bot cuaca
- Bot pencari gambar/meme
- Bot polling/voting grup
- Bot moderasi grup
- Bot AI chat sederhana
- Bot tracking keuangan
- Bot scraping notifikasi harga/produk
- Bot quiz dengan leaderboard
- Bot webhook integrasi (GitHub, monitoring, dll)

### Babak kedua — ide yang lebih "menarik" (masih dianggap kurang):
1. Bot "second brain" via forward (kategorisasi otomatis link/foto/voice note)
2. Bot notifikasi perubahan dari scraping halaman publik
3. Voice note jadi transcript + summary otomatis
4. Bot roleplay simulator (latihan interview, negosiasi, dll)
5. Bot yang "ngintip" GitHub sendiri, kasih summary commit
6. Group bot jadi "wasit debat otomatis" / fact-checker
7. Bot kontrol rumah/server dari chat (Raspberry Pi, VPS)
8. Bot auto-isi form berulang
9. Bot "AI dengan ingatan" jangka panjang
10. Bot jadi "dealer" game text-based multiplayer di grup

### Babak ketiga — ide yang akhirnya dianggap PALING MENARIK:
1. **Bot versi digital diri sendiri 10 tahun lalu / 10 tahun lagi** ⭐ (ini yang dipilih untuk dikembangkan)
2. Bot yang nebak mood dari pola ketikan, menyesuaikan personality
3. "Oracle" — bot yang jawab pertanyaan dengan gabungan data absurd/acak
4. Bot "hantu" di grup — nyimpen chat, "bangkit" ngomongin kenangan (throwback otomatis)
5. Bot yang nyamar jadi orang lain di grup (gaya ngetik mirip, untuk prank/eksperimen sosial)
6. Bot detektif — nyusun teori dari potongan informasi yang diberikan
7. Bot dengan dunia fiksi yang terus "hidup" walau tidak dibuka (world-state berjalan sendiri)
8. Bot yang belajar pola belanja dari foto struk
9. Bot interpreter mimpi yang nyambungin ke pola hidup user dari chat
10. Bot yang "ngerjain" user biar jujur ke diri sendiri (confront kontradiksi dari waktu ke waktu)

---

## 3. KONSEP UTAMA PROJECT: PAST YOU / FUTURE YOU

Ide final yang dipilih: bot Telegram dengan dua (atau lebih) persona AI:

- **Past You** — representasi diri di masa lalu, dibentuk dari data lama (chat lama, jurnal, caption medsos, atau hasil kuesioner reflektif di awal)
- **Future You** — representasi diri di masa depan, dibentuk dari goal/value yang ditulis sekarang, diproyeksikan sebagai "sudah tercapai"

User boleh bebas memilih fokus ke salah satu, atau dua-duanya sekaligus (switchable).

### Sumber data untuk membentuk persona:
**Past You:**
- Export chat WA/Telegram lama
- Jurnal/diary digital (kalau ada)
- Caption IG lama, status lama
- Atau kuesioner awal: "gimana gue dulu mikir soal X, Y, Z"

**Future You:**
- User menjawab prompt reflektif tentang goal, value, kondisi ideal 10 tahun ke depan
- Ini jadi semacam "system prompt" untuk persona tersebut

### Fitur tambahan yang disepakati menarik:
- **Random check-in** — bot menyapa duluan di waktu tak terduga
- **Kontras otomatis** — bot membandingkan cara berpikir user dulu vs sekarang untuk topik yang sama
- **Time capsule** — pesan yang dikunci, baru terbuka di tanggal tertentu nanti
- **Multi-persona switching** — ganti mode ngobrol: Past You / Future You / Now
- **Emotional tone shifting** — Past You lebih naive/polos, Future You lebih tenang/bijaksana
- **Mood/emotional tracking diam-diam** — bot mencatat pola nada emosi dari waktu ke waktu
- **Kemampuan membaca foto** — karena model AI yang dipakai punya kemampuan vision (VL), bisa dipakai untuk membaca foto tulisan tangan lama, foto struk belanja, dll

### Catatan etis yang disampaikan:
Karena ini menyentuh sisi psikologis, perlu ada batasan — jangan sampai bot malah memperkuat overthinking atau nostalgia berlebihan secara tidak sehat. Bot tidak menggantikan saran medis/psikologis profesional, sifatnya tetap reflektif.

---

## 4. PERTANYAAN DASAR: PERLU SERVER NGGAK?

Pertanyaan awal: apakah bot ini perlu "sesuatu yang nyala terus" supaya bisa aktif, dan apakah itu artinya laptop harus nyala 24 jam.

**Jawaban:** Ya, perlu ada proses yang nyala terus untuk bot bisa mendengar dan membalas pesan — TAPI itu bukan harus laptop pribadi. Ada dua elemen yang perlu dibedakan:

- **Laptop/komputer pribadi** — hanya dipakai untuk develop/testing kode. Setelah kode jadi dan dipindahkan ke server lain, laptop boleh dimatikan.
- **Server** — komputer lain (milik provider cloud) yang memang didesain nyala 24/7, disewa/dipinjam untuk menjalankan program secara terus-menerus.

Analogi yang dipakai: laptop = bengkel tempat bikin mobil, server = jalan raya tempat mobil itu beneran jalan terus-menerus.

Alur umum:
1. Develop & test kode di laptop
2. Kode disimpan di GitHub (opsional tapi disarankan, untuk backup & kemudahan deploy)
3. Kode di-deploy ke server (VPS atau platform hosting)
4. Server menjalankan program 24/7, lepas dari status laptop

---

## 5. PERBEDAAN BOT DENGAN AI VS TANPA AI

### Bot TANPA AI ("bot talk" biasa):
- Jalan berdasarkan aturan/kode eksplisit yang ditulis manual
- Contoh: command tertentu → jawaban template tetap
- Semua respons ditentukan di awal oleh pembuatnya
- Masalah untuk project ini: tidak bisa "terasa hidup", harus menulis ribuan kemungkinan respons manual, tidak bisa menjawab hal tak terduga

### Bot DENGAN AI (pakai LLM):
- Tidak ada jawaban hardcode — tiap pesan dikirim ke model AI untuk digenerate secara dinamis
- Berdasarkan: instruksi awal (system prompt), history chat sebelumnya, pesan baru
- Bisa "berpikir", menyesuaikan gaya bicara, terasa berkembang seiring waktu

**Kesimpulan:** Project Past You/Future You WAJIB menggunakan AI, tidak bisa dengan bot talk biasa — tidak ada cara membuatnya terasa hidup tanpa LLM di belakangnya.

---

## 6. SOAL AI PROVIDER & MODEL YANG DIPAKAI

User memiliki akses ke AI provider pihak ketiga yang OpenAI-compatible (artinya API-nya bisa dipanggil dengan format yang sama seperti OpenAI, tinggal ganti base URL dan API key).

Di dalam provider tersebut tersedia banyak model, termasuk model gratis dari berbagai penyedia (DeepSeek, GLM, NVIDIA, dll), dengan jatah token gratis harian (disebutkan sekitar 20 juta token per hari untuk model gratis).

**Model yang dipilih user:** `nvidia/nemotron-3.5-super-vl-free`

Catatan soal model ini:
- Kemungkinan merupakan model NVIDIA Nemotron ukuran besar ("Super") dengan kemampuan **Vision-Language (VL)** — artinya bisa memahami gambar/foto, tidak hanya teks
- Ini membuka kemungkinan fitur tambahan: membaca foto tulisan tangan/jurnal lama, foto struk belanja, dll
- Nemotron umumnya didesain kuat untuk reasoning dan instruction-following, relevan untuk kebutuhan menjaga konsistensi persona
- Jatah 20 juta token/hari jauh lebih dari cukup untuk kebutuhan chat personal harian (yang biasanya hanya memakai ribuan-puluhan ribu token)

**Penekanan penting:** User akan memberikan API key provider ini nantinya. Disarankan untuk TIDAK menaruh API key di percakapan chat biasa — sebaiknya langsung disimpan di file environment variable (`.env`) saat sudah masuk ke tahap coding/terminal, demi keamanan.

---

## 7. KONSEP "BOT BELAJAR TENTANG USER" — CARA KERJA SEBENARNYA

Ini bagian penting yang diluruskan dalam diskusi, supaya tidak ada miskonsepsi:

**Fakta teknis:** Model AI (seperti Nemotron) itu sendiri TIDAK "belajar" secara permanen dari chat. Struktur/otak model itu tetap (frozen), tidak berubah walau diajak ngobrol jutaan kali.

**Yang sebenarnya terjadi — ilusi "belajar" dibangun lewat sistem MEMORY eksternal:**

Bukan model yang makin pintar sendiri (seperti manusia belajar), tapi ada sistem DI LUAR model yang terus mengumpulkan catatan tentang user, dan catatan itu "dibisikkan" kembali ke AI setiap kali user chat — sehingga TERLIHAT seperti AI makin paham user, padahal AI diberi "contekan" tiap saat.

Efek ke user tetap sama persis seperti yang dibayangkan — makin lama makin terasa "bot paham gue" — hanya saja mekanismenya berbeda dari yang mungkin dibayangkan (bukan "belajar" ala manusia).

### Cara membangun sistem memory ini:

**1. Onboarding — wawancara panjang di awal**
Bot mengajukan serangkaian pertanyaan reflektif mendalam (bukan cuma 1-2 pertanyaan) soal value, ketakutan, goal, cara berpikir user. Ini jadi fondasi data pertama. User menyetujui bahwa onboarding ini boleh panjang.

**2. Ekstraksi pola dari tiap sesi chat**
Setelah user selesai ngobrol, ada proses di belakang layar (menggunakan AI juga, panggilan terpisah) yang membaca ulang chat dan mengekstrak insight penting (misal: "user sedang insecure soal karir", "user benci dibanding-bandingkan dengan teman", "user suka menulis jam 11 malam"). Insight ini (bukan chat mentah) disimpan ke database.

**3. Ekstraksi dari foto**
Karena model mendukung vision, foto yang dikirim user (jurnal lama, struk belanja, dll) juga bisa dibaca dan diekstrak insight-nya dengan cara yang sama.

**4. Pemakaian ulang catatan**
Setiap kali user mulai chat baru, sebelum AI menjawab, sistem menarik catatan-catatan relevan (bukan semua, hanya yang nyambung dengan topik saat ini) dan menyisipkannya ke instruksi AI. Inilah yang membuat bot terlihat "ingat dan paham" user secara bertahap makin dalam.

**5. Dasar untuk fitur proaktif**
Catatan yang terkumpul ini juga jadi basis untuk fitur bot menyapa/bertanya duluan secara relevan (dibahas lebih detail di bagian 10).

### Diagram alur sederhana:
```
User chat → disimpan mentah sementara
         ↓
Proses ekstraksi (pakai AI juga) → ambil insight penting
         ↓
Insight disimpan permanen di "memory bank" (database)
         ↓
Chat berikutnya → ambil memory relevan → suntik ke AI → AI jawab lebih "paham"
```

### Keputusan soal onboarding:
User setuju onboarding boleh panjang (tidak masalah dijawab panjang atau pendek, tapi lebih baik panjang supaya bot benar-benar memahami diri user secara mendalam).

Hal yang masih perlu diputuskan: apakah user ingin bisa melihat/mengedit memory yang disimpan bot tentang dirinya, atau biarkan sepenuhnya otomatis tanpa dilihat.

---

## 8. PILIHAN HOSTING/SERVER — PERBANDINGAN LENGKAP

Daftar lengkap opsi yang dibahas:

### 1. Laptop pribadi
- Hanya untuk development/testing
- Begitu laptop mati/tidur/koneksi putus, bot ikut mati
- Tidak cocok untuk produksi jangka panjang

### 2. Oracle Cloud Free Tier
- Website: oracle.com/cloud/free
- VPS gratis **selamanya** (bukan trial yang habis sebulan)
- Nyala 24/7 tanpa batas waktu
- Perlu daftar akun + verifikasi kartu kredit (tidak dikenakan charge selama di batas free tier)
- Setup awal paling teknis dibanding opsi lain
- Paling direkomendasikan untuk keberlangsungan jangka sangat panjang (misal niat 10 tahun)

### 3. Railway ⭐ (dipilih user untuk memulai)
- Website: railway.app
- Diberi jatah **$5 kredit gratis per bulan** (bukan jatah "jam", tapi jatah nominal dolar berdasarkan pemakaian resource/CPU/RAM/durasi nyala)
- Program yang nyala 24/7 terus memakan kredit tersebut
- Kalau kredit habis sebelum akhir bulan, bot akan mati sampai reset bulan berikutnya atau top-up
- Untuk bot Telegram sederhana (teks, belum berat), kemungkinan besar $5/bulan cukup, tapi tidak dijamin gratis selamanya kalau fitur makin berat (makin banyak memory, makin banyak proses background)
- Paling gampang untuk pemula: tinggal connect GitHub, auto-deploy
- Mendukung mode polling langsung tanpa perlu setup webhook

### 4. Render
- Website: render.com
- Mirip Railway, ada free tier
- Catatan: versi gratis sering "sleep" kalau nganggur lama, menyebabkan delay respons pertama — kurang ideal untuk bot chat yang perlu responsif

### 5. Fly.io
- Website: fly.io
- Free tier tersedia, lebih dekat ke konsep "VPS kecil" dikemas modern
- Perlu install CLI mereka untuk deploy — sedikit lebih teknis dari Railway/Render

### 6. Vercel
- Platform yang sudah biasa dipakai user untuk hosting web
- **Berbeda konsep fundamental** dari VPS/Railway: bersifat **serverless** — nyala hanya saat dipanggil (request), lalu "tidur" lagi
- Cara hitung biaya: berdasarkan jumlah pemanggilan (request) dan durasi proses tiap panggilan, BUKAN berdasarkan lama nyala
- Untuk bot personal yang tidak dipanggil ribuan kali sehari, besar kemungkinan tetap gratis terus-menerus
- **WAJIB menggunakan mode webhook**, tidak bisa mode polling (karena proses mati setelah beberapa detik, tidak bisa terus-menerus "nanya" ke Telegram)
- Tidak menyimpan state/memory antar request secara otomatis — history/memory HARUS disimpan di database eksternal (misal Supabase, MongoDB Atlas)
- Butuh pemahaman konsep tambahan (webhook) di awal, sedikit lebih kompleks untuk setup pertama kali

### 7. PythonAnywhere
- Website: pythonanywhere.com
- Khusus Python, gampang untuk pemula
- Free tier ada batas waktu proses per hari, jadi tidak benar-benar 24/7 kecuali upgrade ke berbayar

### 8. GitHub (sebagai klarifikasi)
- GitHub BUKAN tempat menjalankan program secara live 24/7 — fungsinya hanya penyimpanan kode (seperti "lemari arsip")
- GitHub Actions ada, tapi didesain untuk tugas singkat berkala, bukan proses yang harus terus mendengarkan pesan masuk — tidak cocok untuk kebutuhan bot ini

### Keputusan akhir soal hosting:
User tertarik ke **Railway** untuk memulai (karena lebih simpel, mode polling langsung jalan tanpa perlu setup webhook dari awal), dengan opsi pindah ke **Vercel + webhook + database eksternal (Supabase)** nanti jika diperlukan (misalnya kalau kena limit biaya di Railway).

---

## 9. POLLING VS WEBHOOK — PENJELASAN DETAIL

Dua cara berbeda agar bot bisa "tahu" ada pesan masuk dari Telegram.

### POLLING — bot yang rajin bertanya terus-menerus
**Analogi:** Seperti menelepon kurir setiap 5 menit, "paket saya sudah sampai belum?" berulang kali, walau jawabannya "belum" terus — sampai akhirnya jawabannya "sudah", baru diproses.

**Cara kerja teknis:** Program bot bertanya ke server Telegram setiap beberapa detik, "ada pesan baru untuk saya?" Jika tidak ada, bertanya lagi beberapa detik kemudian. Jika ada, baru diproses dan dibalas.

**Konsekuensi:** Program HARUS nyala terus-menerus agar bisa terus bertanya. Jika program mati, ia berhenti bertanya sehingga tidak akan tahu ada pesan masuk.

**Cocok untuk:** Railway, VPS, platform yang mendukung proses nyala nonstop.

### WEBHOOK — bot yang menunggu "ditelepon"
**Analogi:** Memberi nomor HP ke kurir, bilang "kalau paket sudah sampai, KAMU yang telepon saya duluan." Tidak perlu bertanya terus, cukup menunggu HP berbunyi.

**Cara kerja teknis:** Memberi tahu server Telegram, "kalau ada pesan masuk untuk bot saya, langsung kirim ke alamat (URL) ini." Program tidak perlu nyala menunggu terus-menerus — boleh "tidur", dan hanya "terbangun" saat Telegram benar-benar mengirim pesan.

**Konsekuensi:** Program tidak perlu nyala nonstop. Boleh nganggur/mati saat tidak ada pesan, baru aktif sebentar saat ada yang masuk.

**Cocok untuk:** Platform serverless seperti Vercel yang memang didesain untuk "bangun sebentar, proses, tidur lagi."

### Ringkasan:
- **Polling** = program rajin bertanya → butuh nyala nonstop → cocok di Railway/VPS
- **Webhook** = program menunggu dipanggil → boleh "tidur" saat tidak dipakai → cocok di Vercel

### Keputusan:
Project ini akan memulai dengan **mode polling** di Railway (lebih sederhana untuk tahap awal), dengan opsi beralih ke webhook jika nanti pindah ke Vercel.

---

## 10. FITUR "BOT NGECHAT DULUAN" — SCHEDULER

Poin penting yang diluruskan: fitur bot menyapa/bertanya duluan ke user **tidak ada hubungan langsung** dengan pilihan polling vs webhook. Keduanya adalah hal yang berbeda:

- Polling/webhook mengatur **cara bot TAHU ada pesan MASUK** (arah: user → bot)
- Fitur "ngechat duluan" mengatur **bot berinisiatif mengirim pesan** (arah: bot → user)

### Komponen yang dibutuhkan: SCHEDULER
Semacam "alarm" yang berjalan di background, mengecek secara berkala: "sudah waktunya belum untuk bot mengirim pesan ke user?" Begitu waktu cocok, scheduler memicu bot mengirim pesan tanpa menunggu user mengetik apa pun.

**Di Railway** (karena program sudah nyala 24/7 lewat polling): scheduler mudah ditambahkan sebagai kode kecil yang berjalan paralel — "tidur sekian menit, cek jadwal, kalau waktunya kirim pesan, lakukan."

**Di Vercel** (mode webhook): scheduler butuh "pemicu dari luar" terpisah, misalnya layanan cron job eksternal yang memanggil Vercel di jadwal tertentu.

### Tiga pola jadwal yang dibahas untuk fitur follow-up (contoh kasus: user cerita "lagi belajar LLM"):

**Opsi A — Terjadwal tetap (fixed schedule):**
Pola pasti, misal "tiap hari Minggu jam 7 malam, bot menanyakan progress minggu itu." Presisi dan dapat diprediksi.

**Opsi B — Random dalam rentang waktu:**
Bot memilih waktu acak dalam rentang tertentu (misal jam 7-10 malam, hari apa saja dalam seminggu, minimal sekali seminggu). Terasa lebih natural, tidak robotik.

**Opsi C — Event-triggered + follow-up terjadwal ⭐ (direkomendasikan dan disetujui user):**
Mekanisme:
1. User chat "gue lagi belajar LLM nih"
2. Bot (lewat proses ekstraksi memory) mencatat: *"user starting topic: belajar LLM, tanggal 20 Des 2026"*
3. Sistem otomatis membuat "reminder internal": *"follow-up soal ini di sekitar 1-2 minggu lagi"*
4. Saat waktunya dekat, bot mengirim pesan duluan: "eh, soal LLM yang lo bilang minggu lalu, gimana progressnya?"

Ini dianggap lebih pintar karena bukan sekadar "random menanyakan apa saja", tapi menanyakan hal **spesifik yang relevan** dengan apa yang pernah dibicarakan sebelumnya — membuat bot terasa benar-benar "ingat dan peduli", bukan notifikasi generik.

### Cara kerja gabungan (final):
- **Prioritas utama:** follow-up spesifik berdasarkan topik yang pernah dibahas user (dari sistem memory)
- **Pengisi kekosongan:** check-in umum random/terjadwal, dipakai kalau kebetulan tidak ada follow-up spesifik yang jatuh tempo

---

## 11. ARSITEKTUR LENGKAP PROJECT

Ringkasan seluruh komponen teknis yang akan digunakan:

### 1. Platform Messaging — Telegram Bot API
- Jembatan antara user dan program
- Dibuat lewat **BotFather** (bot resmi Telegram) untuk mendapatkan **API Token**

### 2. Bahasa Pemrograman + Library — Python
- Library utama: `python-telegram-bot` atau `aiogram` (komunikasi dengan Telegram API)
- Library `openai` (resmi, tapi kompatibel dipakai ke provider NVIDIA/pihak ketiga user)

### 3. Otak AI — NVIDIA Nemotron 3.5 Super VL (via provider pihak ketiga)
- Generate jawaban berdasarkan instruksi + konteks yang diberikan
- Terhubung via `base_url` dan `api_key` dari provider, format kompatibel OpenAI
- Mendukung input gambar (vision) selain teks

### 4. Penyimpanan Data — Database
Tiga lapis kebutuhan:
- **a. Chat history (sementara/per sesi):** agar AI nyambung dalam satu obrolan
- **b. Memory jangka panjang (permanen):** insight tentang user yang diekstrak dari waktu ke waktu
- **c. Jadwal follow-up:** catatan topik yang perlu ditanyakan progresnya, dan kapan

Pilihan tools:
- Simpel: **SQLite** (file database lokal, tanpa server terpisah)
- Lebih kuat/fleksibel: **Supabase** atau **PostgreSQL** (ada free tier)

### 5. Sistem Persona — Prompt Engineering
- Tiap persona (Past You / Future You / default) punya **system prompt** sendiri
- User bisa switch persona lewat command (misal `/past`, `/future`, `/now`)

### 6. Proses Ekstraksi Memory — "Otak kedua" di belakang layar
- Setelah sesi chat, proses terpisah (pakai AI juga) membaca ulang obrolan dan menentukan apa yang penting untuk diingat
- Hasil disimpan ke database memory

### 7. Scheduler — Komponen untuk "bot ngechat duluan"
- Berjalan di background, mengecek follow-up spesifik yang jatuh tempo dan jadwal check-in umum
- Tools: library Python `APScheduler`, atau fitur cron bawaan platform hosting

### 8. Hosting/Server — Railway (pilihan awal)
- Tempat semua kode berjalan 24/7, lepas dari status laptop
- Develop & test di laptop → push ke GitHub → deploy ke Railway
- Mode: Polling

### 9. (Opsional, nanti) GitHub — Penyimpanan kode
- Bukan untuk menjalankan bot, tapi untuk menyimpan & versioning kode, memudahkan koneksi auto-deploy ke Railway

### Diagram Alur Keseluruhan:
```
User kirim pesan di Telegram
        ↓
Railway (program nyala 24/7, mode polling)
        ↓
Cek: pesan ini masuk kategori apa? (chat biasa / command / foto)
        ↓
Ambil memory relevan dari database
        ↓
Gabungin: system prompt (persona) + memory + history + pesan baru
        ↓
Kirim ke NVIDIA Nemotron (API)
        ↓
Terima jawaban → kirim balik ke user di Telegram
        ↓
(Di background, terpisah) → proses ekstraksi memory dari chat ini → simpan ke database
        ↓
(Terpisah lagi) → Scheduler terus jalan, mengecek jadwal follow-up/check-in
```

---

## 12. KEPUTUSAN YANG SUDAH DIAMBIL

1. ✅ Konsep project: Bot Telegram "Past You / Future You" dengan AI, bersifat personal dan reflektif
2. ✅ Bot WAJIB menggunakan AI (LLM), bukan bot talk/rule-based biasa
3. ✅ Model AI yang dipakai: `nvidia/nemotron-3.5-super-vl-free` (via provider pihak ketiga, OpenAI-compatible, jatah ~20 juta token/hari gratis)
4. ✅ Onboarding di awal boleh panjang/detail — demi membangun fondasi "memory" yang kuat tentang diri user
5. ✅ Sistem memory dibangun lewat ekstraksi insight dari tiap chat (dan foto), bukan "model belajar sendiri" secara literal
6. ✅ Hosting awal: **Railway**, mode **polling** (lebih sederhana untuk pemula, tidak perlu setup webhook dari awal)
7. ✅ Opsi pindah ke Vercel + webhook + database eksternal (Supabase) sebagai rencana cadangan jika Railway kena limit biaya
8. ✅ Fitur follow-up proaktif: kombinasi event-triggered (berdasarkan topik yang pernah dibahas) + check-in umum sebagai pengisi

---

## 13. HAL YANG MASIH PERLU DIPUTUSKAN

1. ❓ Apakah user ingin bisa melihat/mengedit memory yang disimpan bot tentang dirinya, atau full otomatis tanpa bisa dilihat?
2. ❓ Isi spesifik pertanyaan onboarding — berapa banyak pertanyaan, topik apa saja yang perlu dicakup (value, ketakutan, goal, kebiasaan, dll)
3. ❓ Apakah Past You dan Future You dua-duanya dibangun sekaligus di awal, atau mulai dari salah satu dulu?
4. ❓ Database mana yang dipakai: SQLite (simpel, lokal) atau Supabase/PostgreSQL (lebih kuat, bisa diakses dari mana saja)?
5. ❓ Pola jadwal check-in umum (pengisi di luar follow-up spesifik): mau pakai jadwal tetap, random, atau campuran?
6. ❓ Nama provider AI pihak ketiga secara spesifik (untuk memastikan format API, base URL, dll saat mulai coding)

---

## 14. LANGKAH SELANJUTNYA

Urutan pengerjaan yang disepakati (step by step):

1. **Langkah 1:** Bikin bot Telegram paling basic — bisa connect dan membalas "halo" saja (memastikan koneksi dasar beres)
2. **Langkah 2:** Sambungkan ke API provider AI (test: kirim 1 pesan, dapat balasan dari Nemotron)
3. **Langkah 3:** Gabungkan keduanya — pesan user dari Telegram diteruskan ke AI, balasan AI dikirim balik ke user
4. **Langkah 4:** Tambahkan system prompt untuk membuat persona pertama (misal Past You dulu)
5. **Langkah 5:** Tambahkan penyimpanan history (agar nyambung antar pesan dalam sesi)
6. **Langkah 6:** Tambahkan satu per satu fitur lanjutan:
   - Onboarding panjang di awal
   - Proses ekstraksi memory otomatis
   - Dukungan membaca foto (vision)
   - Scheduler untuk follow-up & check-in proaktif
   - Time capsule
   - Multi-persona switching
   - Mood/emotional tracking
7. **Langkah 7:** Deploy ke Railway agar bot nyala 24/7 tanpa bergantung laptop
8. **Langkah 8 (opsional, jika diperlukan nanti):** Migrasi ke Vercel + webhook + database eksternal jika Railway mencapai limit biaya

---

## CATATAN PENTING TAMBAHAN

- **Keamanan API key:** Jangan pernah menaruh API key di percakapan chat biasa. Simpan di file `.env` saat sudah masuk tahap coding di terminal/code editor.
- **Realita soal "aktif 10 tahun":** Tidak ada platform gratis yang bisa menjamin 100% aktif nonstop selama 10 tahun tanpa gangguan apa pun (kebijakan platform bisa berubah, akun bisa di-suspend jika lama tidak aktif, dll). Yang paling menentukan keberlangsungan jangka panjang bukan cuma platform, tapi juga konsistensi user dalam maintain dan update kode seiring waktu (API berubah, library update, dll).
- **Soal "AI belajar":** Penting diingat bahwa AI tidak benar-benar "belajar" secara permanen seperti manusia — yang terjadi adalah sistem memory eksternal yang terus mengumpulkan dan menyuntikkan ulang catatan tentang user ke dalam instruksi AI setiap kali chat. Efeknya ke user tetap terasa sama (bot makin "paham"), tapi mekanismenya berbeda dari ekspektasi awal.

---

*Dokumen ini adalah rangkuman lengkap diskusi perencanaan project per 20 Desember 2026. Akan diperbarui seiring project berkembang dan keputusan baru diambil.*
