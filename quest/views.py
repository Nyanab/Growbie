from datetime import timedelta

from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone

from . import services
from .forms import DeadlineForm, PetNameForm, YouForm
from .models import Deadline, Profile, Quest
from django.shortcuts import render
from django.contrib.auth.decorators import login_required

def get_profile():
    profile, _ = Profile.objects.get_or_create(pk=1)
    return profile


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
        xp, quests, used_ai = services.make_quests(cd["title"], cd["due"], cd["materi"])
        d = Deadline.objects.create(title=cd["title"], due=cd["due"],
                                    materi=cd["materi"], reward_xp=xp)
        Quest.objects.bulk_create(
            [Quest(deadline=d, text=q["text"], minutes=q["minutes"]) for q in quests])
        if used_ai:
            messages.success(request, f"Deadline added! {len(quests)} quests ready.")
        else:
            messages.info(request, "AI isn't available, so we used basic quests instead.")
        return redirect("home")
    return render(request, "quest/deadline_add.html", {"form": form})

@login_required
def profile(request):
    user = request.user

    context = {
        "username": user.username,
        "status": "Procrastinator in Training",
        "joined_on": user.date_joined.strftime("%d/%m/%Y"),

        # Nanti dihitung dari database quest
        "finished_deadlines": 0,
        "xp": 0,
        "unfinished_deadlines": 0,
        "highest_streak": 0,

        # Nanti diambil dari database pet
        "pet_name": "Your Pet",
        "pet_status": "Offspring",
        "pet_emoji": "🐣",
    }

    return render(request, "quest/profile.html", context)