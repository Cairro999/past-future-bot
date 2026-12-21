# Backup manual semua tabel Supabase ke file JSON di folder backups/
# Jalankan dari root project:  python scripts\backup_supabase.py
import io
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx
from bot.config import SUPABASE_URL, SUPABASE_KEY, SUPABASE_HEADERS

TABLES = ["chat_history", "onboarding_answers", "user_memories", "follow_ups", "time_capsules"]


def main():
    if not SUPABASE_URL or not SUPABASE_KEY:
        print("ERROR: SUPABASE_URL / SUPABASE_KEY tidak diatur di .env")
        sys.exit(1)

    dump = {}
    for table in TABLES:
        url = f"{SUPABASE_URL}/rest/v1/{table}"
        rows = []
        offset = 0
        while True:
            resp = httpx.get(
                url,
                headers={**SUPABASE_HEADERS, "Prefer": "return=representation"},
                params={"select": "*", "limit": "1000", "offset": str(offset)},
                timeout=30,
            )
            if resp.status_code != 200:
                print(f"ERROR baca tabel {table}: {resp.status_code} {resp.text[:200]}")
                break
            batch = resp.json()
            rows.extend(batch)
            if len(batch) < 1000:
                break
            offset += 1000
        dump[table] = rows
        print(f"{table}: {len(rows)} baris")

    os.makedirs("backups", exist_ok=True)
    filename = f"backups/backup_{datetime.now():%Y%m%d_%H%M%S}.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(dump, f, ensure_ascii=False, indent=1)
    total = sum(len(v) for v in dump.values())
    print(f"\nSelesai. Total {total} baris tersimpan di {filename}")


if __name__ == "__main__":
    main()
