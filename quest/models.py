from django.db import models
from django.utils import timezone


def to_roman(n):
    """1 -> I, 4 -> IV, 12 -> XII, ..."""
    values = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
              (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for value, symbol in values:
        while n >= value:
            out += symbol
            n -= value
    return out


class Profile(models.Model):

    display_name = models.CharField(max_length=40, blank=True)
    avatar = models.ImageField(upload_to="avatars/", blank=True)
    pet_name = models.CharField(max_length=30, blank=True)
    onboarded = models.BooleanField(default=False)
    streak = models.PositiveIntegerField(default=0)
    xp_balance = models.PositiveIntegerField(default=50)
    pet_food_xp = models.PositiveIntegerField(default=0)
    last_active = models.DateField(null=True, blank=True)

    created_at = models.DateField(auto_now_add=True)
    highest_streak = models.PositiveIntegerField(default=0)

    # XP needed for each evolution stage
    ADOLESCENT_XP = 100
    ADULT_XP = 300
    # Extra XP AFTER Adult at which Commitment I, II, III unlock
    COMMITMENT_STEPS = [100, 250, 500]
    # After the last step above, every further Commitment level costs this much more XP (no limit)
    COMMITMENT_REPEAT_XP = 500

    def __str__(self):
        return self.display_name or "Profile"

    @property
    def initial(self):
        return (self.display_name[:1] or "?").upper()

    @property
    def streak_now(self):
        """Streak shown on Home: 0 if yesterday was missed."""
        if not self.last_active:
            return 0
        gap = (timezone.localdate() - self.last_active).days
        return self.streak if gap <= 1 else 0

    @property
    def pet_stage(self):
        if self.pet_food_xp >= self.ADULT_XP:
            return 3
        elif self.pet_food_xp >= self.ADOLESCENT_XP:
            return 2
        return 1

    @property
    def next_evolution_target(self):
        if self.pet_stage == 1:
            return self.ADOLESCENT_XP
        elif self.pet_stage == 2:
            return self.ADULT_XP
        return None

    # ---- Commitment: unlocks after Adult, never ends ----

    def _commitment_threshold(self, level):
        """Extra XP (after Adult) needed to reach this Commitment level."""
        if level <= 0:
            return 0
        steps = self.COMMITMENT_STEPS
        if level <= len(steps):
            return steps[level - 1]
        return steps[-1] + (level - len(steps)) * self.COMMITMENT_REPEAT_XP

    @property
    def commitment_badge_level(self):
        if self.pet_food_xp < self.ADULT_XP:
            return 0
        extra = self.pet_food_xp - self.ADULT_XP
        steps = self.COMMITMENT_STEPS
        if extra >= steps[-1]:
            return len(steps) + (extra - steps[-1]) // self.COMMITMENT_REPEAT_XP
        return sum(1 for step in steps if extra >= step)

    @property
    def commitment_badge_roman(self):
        level = self.commitment_badge_level
        return f"Commitment {to_roman(level)}" if level else ""

    # ---- XP bar: evolution first, then Commitment levels forever ----

    @property
    def _progress_state(self):
        """Return (start, target, goal_name) for the current XP bar."""
        xp = self.pet_food_xp
        if xp < self.ADOLESCENT_XP:
            return 0, self.ADOLESCENT_XP, "Adolescent"
        if xp < self.ADULT_XP:
            return self.ADOLESCENT_XP, self.ADULT_XP, "Adult"
        level = self.commitment_badge_level
        start = self.ADULT_XP + self._commitment_threshold(level)
        target = self.ADULT_XP + self._commitment_threshold(level + 1)
        return start, target, f"Commitment {to_roman(level + 1)}"

    @property
    def progress_target(self):
        return self._progress_state[1]

    @property
    def progress_goal_name(self):
        return self._progress_state[2]

    @property
    def progress_percent(self):
        start, target, _ = self._progress_state
        pct = round((self.pet_food_xp - start) / (target - start) * 100)
        return max(0, min(100, pct))


class Deadline(models.Model):
    title = models.CharField(max_length=100)
    due = models.DateTimeField()
    reward_xp = models.PositiveIntegerField(default=50)
    materi = models.TextField(blank=True, default="")
    reward_claimed = models.BooleanField(default=False)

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

    detail = models.CharField(max_length=300, blank=True, default="")