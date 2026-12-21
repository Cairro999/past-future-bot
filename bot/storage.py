import re
import logging
from datetime import datetime, timedelta, timezone

import httpx

from .config import (
    SUPABASE_CHAT_URL,
    SUPABASE_ONBOARD_URL,
    SUPABASE_MEMORY_URL,
    SUPABASE_FOLLOWUP_URL,
    SUPABASE_CAPSULE_URL,
    SUPABASE_EXPENSE_URL,
    SUPABASE_HEADERS,
)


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
        response = httpx.get(
            table_url,
            headers={**SUPABASE_HEADERS, "Prefer": "return=representation"},
            params=params,
            timeout=15,
        )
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


def supabase_delete(table_url: str, params: dict):
    if not table_url or not SUPABASE_HEADERS:
        return
    try:
        httpx.delete(table_url, headers=SUPABASE_HEADERS, params=params, timeout=15)
    except Exception as e:
        logging.error(f"Supabase delete error: {e}")


# ---- chat history ----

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


def get_known_user_ids(limit: int = 50):
    data = supabase_get(SUPABASE_CHAT_URL, {"select": "user_id", "limit": str(limit)})
    return list({row["user_id"] for row in data})


# ---- onboarding ----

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


# ---- memory (insight) ----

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


def get_memories_since(user_id: int, days: int = 7, limit: int = 200):
    """Memory dari N hari terakhir (untuk laporan mingguan / mood trend)."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    data = supabase_get(SUPABASE_MEMORY_URL, {
        "user_id": f"eq.{user_id}",
        "created_at": f"gte.{since}",
        "order": "created_at.desc",
        "limit": str(limit),
        "select": "insight,topic,mood,importance,created_at",
    })
    return data if data else []


def search_memories(user_id: int, keyword: str, limit: int = 10):
    """Cari memory yang mengandung kata kunci (untuk kontras dulu vs sekarang)."""
    data = supabase_get(SUPABASE_MEMORY_URL, {
        "user_id": f"eq.{user_id}",
        "insight": f"ilike.*{keyword}*",
        "order": "created_at.desc",
        "limit": str(limit),
        "select": "insight,topic,created_at",
    })
    return data if data else []


def get_old_memories(user_id: int, min_days_old: int = 7, limit: int = 50):
    """Memory yang lebih lama dari N hari (untuk recall momen)."""
    before = (datetime.now(timezone.utc) - timedelta(days=min_days_old)).isoformat()
    data = supabase_get(SUPABASE_MEMORY_URL, {
        "user_id": f"eq.{user_id}",
        "created_at": f"lte.{before}",
        "order": "created_at.desc",
        "limit": str(limit),
        "select": "insight,topic,created_at",
    })
    return data if data else []


def list_memories_with_ids(user_id: int, limit: int = 20):
    """Memory terbaru beserta id (untuk /memory dan /memory del)."""
    data = supabase_get(SUPABASE_MEMORY_URL, {
        "user_id": f"eq.{user_id}",
        "order": "created_at.desc",
        "limit": str(limit),
        "select": "id,insight,topic,created_at",
    })
    return data if data else []


def delete_memory(user_id: int, memory_id: int):
    supabase_delete(SUPABASE_MEMORY_URL, {"id": f"eq.{memory_id}", "user_id": f"eq.{user_id}"})


def get_all_memories_full(user_id: int, limit: int = 1000):
    """Semua memory urut waktu (untuk /story, /export, backup)."""
    data = supabase_get(SUPABASE_MEMORY_URL, {
        "user_id": f"eq.{user_id}",
        "order": "created_at.asc",
        "limit": str(limit),
        "select": "id,insight,topic,mood,importance,created_at",
    })
    return data if data else []


# ---- expenses (tracking pengeluaran) ----

def save_expense(user_id: int, amount: float, item: str = None, category: str = "other"):
    supabase_post(SUPABASE_EXPENSE_URL, {
        "user_id": user_id,
        "amount": amount,
        "item": item or "",
        "category": category or "other",
    })


def get_expenses_since(user_id: int, days: int = 7, limit: int = 500):
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    data = supabase_get(SUPABASE_EXPENSE_URL, {
        "user_id": f"eq.{user_id}",
        "created_at": f"gte.{since}",
        "order": "created_at.desc",
        "limit": str(limit),
        "select": "id,amount,item,category,created_at",
    })
    return data if data else []


def get_recent_expenses(user_id: int, limit: int = 10):
    data = supabase_get(SUPABASE_EXPENSE_URL, {
        "user_id": f"eq.{user_id}",
        "order": "created_at.desc",
        "limit": str(limit),
        "select": "id,amount,item,category,created_at",
    })
    return data if data else []


# ---- follow-up ----

def get_due_follow_ups(now_iso: str):
    return supabase_get(SUPABASE_FOLLOWUP_URL, {
        "status": "eq.pending",
        "scheduled_at": f"lte.{now_iso}",
        "select": "id,user_id,topic,scheduled_at",
        "limit": "10",
    })


def mark_follow_up_sent(follow_up_id):
    supabase_patch(SUPABASE_FOLLOWUP_URL, {"id": f"eq.{follow_up_id}"}, {"status": "sent"})


# ---- time capsule ----

def get_due_capsules(now_iso: str):
    return supabase_get(SUPABASE_CAPSULE_URL, {
        "status": "eq.locked",
        "open_at": f"lte.{now_iso}",
        "select": "id,user_id,message,open_at",
        "limit": "10",
    })


def mark_capsule_opened(capsule_id):
    supabase_patch(SUPABASE_CAPSULE_URL, {"id": f"eq.{capsule_id}"}, {"status": "opened"})
