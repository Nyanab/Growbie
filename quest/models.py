from django.db import models
from django.utils import timezone


class Profile(models.Model):
    """Satu profil untuk satu pemain (belum ada login)."""
    display_name = models.CharField(max_length=40, blank=True)
    avatar = models.ImageField(upload_to="avatars/", blank=True)
    pet_name = models.CharField(max_length=30, blank=True)
    onboarded = models.BooleanField(default=False)
    streak = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.display_name or "Profile"

    @property
    def initial(self):
        return (self.display_name[:1] or "?").upper()

    last_active = models.DateField(null=True, blank=True)

    @property
    def streak_now(self):
        """Streak shown on Home: 0 if yesterday was missed."""
        from django.utils import timezone
        if not self.last_active:
            return 0
        gap = (timezone.localdate() - self.last_active).days
        return self.streak if gap <= 1 else 0


class Deadline(models.Model):
    title = models.CharField(max_length=100)
    due = models.DateTimeField()
    reward_xp = models.PositiveIntegerField(default=50)
    materi = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["due"]

    def __str__(self):
        return self.title

    @property
    def total(self):
        return len(self.quests.all())

    @property
    def done(self):
        return sum(1 for q in self.quests.all() if q.done)

    @property
    def percent(self):
        return round(self.done / self.total * 100) if self.total else 0

    @property
    def is_complete(self):
        return self.total > 0 and self.done == self.total

    @property
    def status(self):
        hours = (self.due - timezone.now()).total_seconds() / 3600
        return "urgent" if hours < 24 else "soon" if hours < 72 else "ok"

    @property
    def time_left(self):
        s = int((self.due - timezone.now()).total_seconds())
        if s <= 0:
            return "Overdue"
        days, rem = divmod(s, 86400)
        hours, rem = divmod(rem, 3600)
        if days:
            return f"{days} day{'s' if days != 1 else ''} left"
        if hours:
            return f"Due in {hours}h"
        return f"Due in {rem // 60}m"


class Quest(models.Model):
    deadline = models.ForeignKey(Deadline, on_delete=models.CASCADE, related_name="quests")
    text = models.CharField(max_length=200)
    minutes = models.PositiveIntegerField(default=25)
    done = models.BooleanField(default=False)

    def __str__(self):
        return self.text