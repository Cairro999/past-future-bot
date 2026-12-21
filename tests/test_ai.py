import os
from dotenv import load_dotenv
from openai import OpenAI
import httpx

load_dotenv()

AI_API_KEY = os.getenv("AI_API_KEY")
AI_BASE_URL = os.getenv("AI_BASE_URL")
AI_MODEL = os.getenv("AI_MODEL", "nvidia/nemotron-3.5-super-vl-free")

if not AI_API_KEY:
    print("ERROR: AI_API_KEY tidak diatur di file .env")
    exit(1)

if not AI_BASE_URL:
    print("ERROR: AI_BASE_URL tidak diatur di file .env")
    exit(1)

# Nonaktifkan proxy agar tidak bentrok dengan OpenAI client
for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
    os.environ.pop(key, None)

print(f"Menguji koneksi ke AI provider...")
print(f"Base URL: {AI_BASE_URL}")
print(f"Model: {AI_MODEL}")
print()

http_client = httpx.Client(proxies={})
client = OpenAI(api_key=AI_API_KEY, base_url=AI_BASE_URL, http_client=http_client)

try:
    response = client.chat.completions.create(
        model=AI_MODEL,
        messages=[
            {"role": "system", "content": "Kamu adalah asisten AI yang membantu."},
            {"role": "user", "content": "Halo, ini test koneksi. Balas dengan 'Koneksi berhasil!'"}
        ],
        temperature=0.7,
        max_tokens=100
    )

    print("=== BALASAN DARI AI ===")
    print(response.choices[0].message.content)
    print("======================")
    print()
    print("Koneksi ke AI provider BERHASIL!")

except Exception as e:
    print(f"ERROR: Koneksi gagal - {e}")
    exit(1)