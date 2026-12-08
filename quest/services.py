from django.db import transaction
from django.utils import timezone
import json
import os
import re

MODEL = os.environ.get("AI_MODEL") or "nvidia/nemotron-3-ultra-550b-a55b:free"

# Nemotron reads this as a switch: "off" = answer directly, no long reasoning
SYSTEM_PROMPT = "detailed thinking off"

PROMPT_TEMPLATE = """Kamu adalah "Quest Master", pelatih belajar yang asik, tegas, dan realistis.
Tugasmu: mengubah satu deadline menjadi rangkaian quest kecil yang bisa langsung dikerjakan.

ATURAN KUALITAS:
1. Jumlah quest 4-7, urut dari pemahaman dasar -> latihan -> review akhir.
2. Setiap quest harus SPESIFIK dan bisa dikerjakan: sebut topik persis dari materi
   dan hasil yang diharapkan. Buruk: "Pelajari limit". Bagus: "Kerjakan 5 soal limit
   bentuk 0/0 sampai bisa tanpa lihat contoh".
3. Awali "t" dengan kata kerja (Pahami, Kerjakan, Rangkum, Tes, Ulangi...).
4. Gunakan teknik belajar aktif: latihan soal, jelaskan ulang dengan kata sendiri,
   flashcard, simulasi kuis. Hindari "baca ulang" saja.
5. Total menit semua quest harus muat dalam sisa waktu (sisakan 20% sebagai buffer).
   Kalau waktunya mepet (<6 jam), fokus ke topik paling penting dan kurangi jumlah quest.
6. Quest terakhir selalu review/simulasi singkat sebelum deadline.
7. "min" = 5-90 menit. "xp" = 10-30, makin sulit atau lama makin besar.
8. "t" maksimal 12 kata, "detail" 1 kalimat berisi cara mengerjakannya.
9. Bahasa Indonesia santai tapi jelas, boleh satu emoji di awal "t".
10. "summary" harus bahasa gaul sehari-hari yang natural, maksimal 15 kata, sebut jumlah
    quest. Hindari kata baku atau puitis seperti "melimpah", "sangat", "dengan demikian".
    Contoh bagus: "Waktunya masih longgar, 6 langkah kecil aja cukup!" atau
    "Tinggal 3 jam, fokus ke 4 hal penting aja ya!"

FORMAT OUTPUT:
Balas HANYA JSON valid, tanpa teks lain, tanpa markdown, tanpa komentar:
{"summary":"1 kalimat penyemangat","quests":[{"t":"...","detail":"...","min":25,"xp":15}]}

Deadline: {title}
Sisa waktu: {jam} jam
Materi: {materi}

CONTOH:
Deadline: Kuis Kalkulus
Sisa waktu: 10 jam
Materi: limit, turunan, aturan rantai
Jawaban:
{"summary":"10 jam cukup banget, kita pecah jadi 5 langkah kecil!","quests":[
{"t":"🧠 Pahami konsep limit dan 3 teknik dasarnya","detail":"Tulis ringkasan 1 halaman: substitusi, faktorisasi, dan perkalian sekawan.","min":30,"xp":15},
{"t":"✍️ Kerjakan 6 soal limit bentuk 0/0","detail":"Kerjakan tanpa melihat contoh, cek jawaban, tandai soal yang salah.","min":40,"xp":25},
{"t":"⚡ Hafalkan 8 rumus turunan dasar","detail":"Buat flashcard, uji diri sampai 8/8 benar.","min":20,"xp":15},
{"t":"🔗 Latihan 5 soal aturan rantai bertingkat","detail":"Mulai dari fungsi bersarang 2 lapis, lalu 3 lapis.","min":40,"xp":25},
{"t":"🏁 Simulasi kuis 15 menit dari soal campuran","detail":"Pakai timer, kerjakan tanpa catatan, lalu perbaiki yang salah.","min":30,"xp":30}]}

Sekarang buat untuk deadline di atas. Balas JSON saja.
"""


def build_prompt(title, hours, materi):
    """Fill {title}, {jam}, {materi} in one pass (the JSON braces stay untouched)."""
    values = {"title": title, "jam": str(hours), "materi": materi}
    return re.sub(r"\{(title|jam|materi)\}", lambda m: values[m.group(1)], PROMPT_TEMPLATE)


def fallback(materi):
    topics = [x.strip() for x in re.split(r"[,;\n]+", materi) if x.strip()][:5]
    quests = [{"text": f"Study and summarize: {t}"[:200], "detail": "", "minutes": 25} for t in topics]
    quests.append({"text": "Do mixed practice questions", "detail": "", "minutes": 40})
    quests.append({"text": "Review notes and key formulas", "detail": "", "minutes": 15})
    total = sum(q["minutes"] for q in quests)
    return max(50, min(300, round(total / 2 / 10) * 10)), quests


def _num(value, default, low, high):
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        number = default
    return max(low, min(high, number))


def parse_ai_reply(raw):
    """Turn the AI's JSON text into (xp, quests, summary). Raises if it is unusable."""
    data = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
    quests = []
    total_xp = 0
    for q in data["quests"][:7]:
        text = str(q.get("t", "")).strip()[:200]
        if not text:
            continue
        quests.append({
            "text": text,
            "detail": str(q.get("detail", "")).strip()[:300],
            "minutes": _num(q.get("min"), 25, 5, 90),
        })
        total_xp += _num(q.get("xp"), 15, 10, 30)
    if not quests:
        raise ValueError("no quests")
    summary = str(data.get("summary", "")).strip()[:200]
    # The deadline's reward is the sum of the quests' XP
    return max(30, min(300, total_xp)), quests, summary


def _ask_ai(title, hours, materi):
    from openai import OpenAI

    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("API key belum diatur")
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=key, timeout=60)
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_prompt(title, hours, materi)},
        ],
        max_tokens=4000,
    )
    return parse_ai_reply(resp.choices[0].message.content or "")


def make_quests(title, due, materi):
    """Return (xp, quests, used_ai, summary). Tidak pernah error: kalau AI gagal, pakai quest dasar."""
    hours = max(1, round((due - timezone.now()).total_seconds() / 3600))
    try:
        xp, quests, summary = _ask_ai(title, hours, materi)
        return xp, quests, True, summary
    except Exception as e:
        print(f"[AI ERROR] {type(e).__name__}: {e}")
        xp, quests = fallback(materi)
        return xp, quests, False, ""


def register_activity(profile):
    """Call this whenever the player completes a quest."""
    today = timezone.localdate()
    if profile.last_active == today:
        return
    if profile.last_active and (today - profile.last_active).days == 1:
        profile.streak += 1
    else:
        profile.streak = 1
    profile.last_active = today
    profile.highest_streak = max(
    profile.highest_streak,
    profile.streak)
    profile.save()


def feed_pet_service(profile, xp_amount=5):
    """Mengurangi xp_balance pemain dan menambahkannya ke pet_food_xp."""
    if profile.xp_balance <= 0:
        return {
            "success": False,
            "message": "XP tidak cukup! Selesaikan quest dulu untuk mendapatkan XP."
        }

    actual_feed = min(xp_amount, profile.xp_balance)
    old_stage = profile.pet_stage
    old_badge = profile.commitment_badge_level
    old_target = profile.progress_target
    old_goal = profile.progress_goal_name

    profile.xp_balance -= actual_feed
    profile.pet_food_xp += actual_feed
    profile.save()

    new_stage = profile.pet_stage
    new_badge = profile.commitment_badge_level

    return {
        "success": True,
        "xp_balance": profile.xp_balance,
        "pet_food_xp": profile.pet_food_xp,
        "pet_stage": new_stage,
        "evolved": new_stage > old_stage,
        "next_target": profile.next_evolution_target,
        "badge_unlocked": new_badge > old_badge,
        "badge_name": profile.commitment_badge_roman,
        # XP bar: progress toward the next goal (evolution, then Commitment levels)
        "progress_percent": profile.progress_percent,
        "progress_target": profile.progress_target,
        "progress_goal": profile.progress_goal_name,
        "bar_reset": profile.progress_target != old_target,
        "previous_target": old_target,
        "previous_goal": old_goal,
    }


def claim_deadline_reward(profile, deadline):
    """Give the deadline's XP once, when all of its quests are done.

    Returns the XP given, or 0 if the deadline isn't complete or was already claimed.
    Un-checking a quest later never takes the XP back and never lets it be claimed twice.
    """
    if not deadline.is_complete:
        return 0
    with transaction.atomic():
        claimed = deadline.__class__.objects.filter(
            pk=deadline.pk, reward_claimed=False
        ).update(reward_claimed=True)
        if not claimed:
            return 0
        profile.xp_balance += deadline.reward_xp
        profile.save(update_fields=["xp_balance"])
    return deadline.reward_xp


def revoke_deadline_reward(profile, deadline):
    """Take a deadline's XP back when one of its quests is un-checked.

    Returns True if there was nothing to take back or the XP was taken back.
    Returns False if the player has already spent that XP (xp_balance is too low),
    so the quest should stay checked. The deadline can then be claimed again
    (once) when it is completed again.
    """
    if not deadline.reward_claimed:
        return True
    with transaction.atomic():
        if profile.xp_balance < deadline.reward_xp:
            return False
        revoked = deadline.__class__.objects.filter(
            pk=deadline.pk, reward_claimed=True
        ).update(reward_claimed=False)
        if revoked:
            profile.xp_balance -= deadline.reward_xp
            profile.save(update_fields=["xp_balance"])
    return True