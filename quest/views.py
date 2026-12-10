from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.http import JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import services
from .forms import DeadlineForm, PetNameForm, YouForm
from .models import Deadline, Profile, Quest

from django.db import transaction


def get_profile():
    profile, _ = Profile.objects.get_or_create(pk=1)
    return profile


# Where the back button on a deadline's page goes, depending on where the player came from
BACK_TARGETS = {
    "home": ("home", "Home"),
    "list": ("deadline_list", "Deadlines"),
}


def _back_key(request):
    key = request.GET.get("from", "home")
    return key if key in BACK_TARGETS else "home"


def _detail_redirect(request, pk):
    """Back to a deadline's page, remembering where the player came from."""
    return redirect(f"{reverse('deadline_detail', args=[pk])}?from={_back_key(request)}")


def welcome_pet(request):
    profile = get_profile()
    form = PetNameForm(request.POST or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("welcome_you")
    return render(request, "quest/welcome_pet.html", {"form": form})


def welcome_you(request):
    profile = get_profile()
    if not profile.pet_name:
        return redirect("welcome_pet")
    form = YouForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.onboarded = True
        obj.save()
        return redirect("home")
    return render(request, "quest/welcome_you.html", {"form": form})


def home(request):
    profile = get_profile()
    if not profile.onboarded:
        return redirect("welcome_pet")
    active = [d for d in Deadline.objects.prefetch_related("quests") if not d.is_complete]
    return render(request, "quest/home.html", {
        "profile": profile,
        "deadlines": active[:4],
        "active_count": len(active),
        "extra": max(0, len(active) - 4),
    })


def deadline_add(request):
    profile = get_profile()
    if not profile.onboarded:
        return redirect("welcome_pet")
    tomorrow = timezone.localtime() + timedelta(days=1)
    form = DeadlineForm(request.POST or None,
                        initial={"date": tomorrow.date(), "time": "09:00"})
    if request.method == "POST" and form.is_valid():
        cd = form.cleaned_data
        xp, quests, used_ai, summary = services.make_quests(cd["title"], cd["due"], cd["materi"])
        d = Deadline.objects.create(title=cd["title"], due=cd["due"],
                                    materi=cd["materi"], reward_xp=xp)
        Quest.objects.bulk_create(
            [Quest(deadline=d, text=q["text"], detail=q.get("detail", ""),
                minutes=q["minutes"]) for q in quests])
        if used_ai:
            messages.success(request, summary or f"Deadline added! {len(quests)} quests ready.")
        else:
            messages.info(request, "AI isn't available, so we used basic quests instead.")
        return redirect("home")
    return render(request, "quest/deadline_add.html", {"form": form})


def deadline_detail(request, pk):
    profile = get_profile()

    if not profile.onboarded:
        return redirect("welcome_pet")

    deadline = get_object_or_404(
        Deadline.objects.prefetch_related("quests"),
        pk=pk
    )

    key = _back_key(request)
    url_name, label = BACK_TARGETS[key]
    return render(request, "quest/deadline_detail.html", {
        "profile": profile,
        "deadline": deadline,
        "back_key": key,
        "back_url": reverse(url_name),
        "back_label": label,
    })


@require_POST
def toggle_quest(request, pk, quest_id):
    profile = get_profile()

    if not profile.onboarded:
        return redirect("welcome_pet")

    quest = get_object_or_404(
        Quest,
        pk=quest_id,
        deadline_id=pk
    )

    deadline = Deadline.objects.prefetch_related("quests").get(pk=pk)

    if quest.done:
        # Un-checking: if this deadline's XP was already given, take it back first
        had_reward = deadline.reward_claimed
        if not services.revoke_deadline_reward(profile, deadline):
            messages.error(
                request,
                "You already spent this deadline's XP, so the quest can't be un-checked.",
            )
            return _detail_redirect(request, pk)
        quest.done = False
        quest.save(update_fields=["done"])
        if had_reward:
            messages.info(request, f"-{deadline.reward_xp} XP (quest un-checked)")
    else:
        quest.done = True
        quest.save(update_fields=["done"])

        # Finishing a quest counts for today's streak
        services.register_activity(profile)

        # Re-read the deadline so "are all quests done?" uses fresh data
        deadline = Deadline.objects.prefetch_related("quests").get(pk=pk)
        xp = services.claim_deadline_reward(profile, deadline)
        if xp:
            messages.success(request, f"Deadline complete! +{xp} XP")

    return _detail_redirect(request, pk)


def profile(request):
    p = get_profile()

    if not p.onboarded:
        return redirect("welcome_pet")

    if request.method == "POST" and request.POST.get("action") == "edit_profile":
        form = YouForm(request.POST, request.FILES, instance=p)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated successfully.")
            return redirect("profile")
        messages.error(request, "Please check your profile details and try again.")
    else:
        form = YouForm(instance=p)

    finished_tasks = Quest.objects.filter(done=True).count()
    unfinished_tasks = Quest.objects.filter(done=False).count()
    total_xp = p.xp_balance + p.pet_food_xp

    status_titles = [
        (100, "Newbie"),
        (200, "Procrastinator in Training"),
        (300, "Deadline Dodger"),
        (400, "Deadline Slayer"),
        (500, "Deadline Hero"),
        (None, "Deadline Legend"),
    ]
    status_title = next(title for threshold, title in status_titles
                        if threshold is None or total_xp < threshold)

    pet_status = {1: "Offspring", 2: "Adolescent", 3: "Adult"}

    return render(request, "quest/profile.html", {
        "profile": p,
        "form": form,
        "joined_on": p.created_at.strftime("%d/%m/%Y"),
        "finished_tasks": finished_tasks,
        "unfinished_tasks": unfinished_tasks,
        "total_xp": total_xp,
        "highest_streak": p.highest_streak,
        "pet_status": pet_status[p.pet_stage],
        "pet_image": f"quest/img/pet_{p.pet_stage}.png",
        "status_title": status_title,
    })


def deadline_list(request):
    profile = get_profile()

    if not profile.onboarded:
        return redirect("welcome_pet")

    deadlines = Deadline.objects.prefetch_related("quests").all()

    due_soon = []
    finished = []

    for deadline in deadlines:
        if deadline.is_complete:
            finished.append(deadline)
        else:
            due_soon.append(deadline)

    return render(request, "quest/deadline_list.html", {
        "profile": profile,
        "due_soon": due_soon,
        "finished": finished,
    })


def pet(request):
    profile = get_profile()
    if not profile.onboarded:
        return redirect("welcome_pet")

    return render(request, "quest/pet.html", {
        "profile": profile,
        "progress_percent": profile.progress_percent,
    })


@require_POST
def feed_pet(request):
    profile = get_profile()
    if not profile.onboarded:
        return JsonResponse({"success": False, "message": "Belum onboard"}, status=403)

    result = services.feed_pet_service(profile, xp_amount=5)
    if not result["success"]:
        return JsonResponse(result, status=400)

    return JsonResponse(result)


@require_POST
def reset_data(request):
    profile = get_profile()
    if not profile.onboarded:
        return redirect("welcome_pet")

    with transaction.atomic():
        # Deleting deadlines also deletes their quests (ForeignKey CASCADE)
        Deadline.objects.all().delete()

        # Put the progress fields back to their model defaults
        for name in ["xp_balance", "pet_food_xp", "streak", "highest_streak", "last_active"]:
            setattr(profile, name, Profile._meta.get_field(name).get_default())
        profile.save()

    messages.success(request, "Your data has been reset.")
    return redirect("profile")