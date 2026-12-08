from django.db import transaction
from django.utils import timezone
import json
import os
import re

MODEL = os.environ.get("AI_MODEL") or "nvidia/nemotron-3-ultra-550b-a55b:free"


def fallback(materi):
    topics = [x.strip() for x in re.split(r"[,;\n]+", materi) if x.strip()][:5]
    quests = [{"text": f"Study and summarize: {t}"[:200], "minutes": 25} for t in topics]
    quests.append({"text": "Do mixed practice questions", "minutes": 40})
    quests.append({"text": "Review notes and key formulas", "minutes": 15})
    total = sum(q["minutes"] for q in quests)
    return max(50, min(300, round(total / 2 / 10) * 10)), quests


def _ask_ai(title, hours, materi):
    from openai import OpenAI

    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("API key belum diatur")
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=key, timeout=60)
    prompt = (
        f"You are a friendly study coach. Deadline: {title}. Time left: about {hours} hours. "
        f"Material: {materi}\n"
        "Rate how hard this deadline is and give an XP reward from 50 (easy) to 300 (very hard). "
        "Then write 4-7 small, ordered, realistic quests (understand basics, practice, review). "
        "Write the quests in the same language as the material. Short, starting with a verb. "
        'Reply with ONLY a JSON object: {"xp": 120, "quests": [{"t": "quest text", "min": 25}]} '
        "where min is minutes (5-90)."
    )
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=4000,
    )
    raw = resp.choices[0].message.content or ""
    data = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
    quests = [
        {"text": str(q.get("t", "")).strip()[:200], "minutes": max(5, min(90, int(q.get("min", 25))))}
        for q in data["quests"][:8]
        if str(q.get("t", "")).strip()
    ]
    if not quests:
        raise ValueError("no quests")
    return max(30, min(300, int(data["xp"]))), quests


def make_quests(title, due, materi):
    """Return (xp, quests, used_ai). Tidak pernah error: kalau AI gagal, pakai quest dasar."""
    from django.utils import timezone

    hours = max(1, round((due - timezone.now()).total_seconds() / 3600))
    try:
        xp, quests = _ask_ai(title, hours, materi)
        return xp, quests, True
    except Exception as e:
        print(f"[AI ERROR] {type(e).__name__}: {e}")
        xp, quests = fallback(materi)
        return xp, quests, False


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