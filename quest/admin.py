from django.contrib import admin

from .models import Deadline, Profile, Quest


class QuestInline(admin.TabularInline):
    model = Quest
    extra = 3


@admin.register(Deadline)
class DeadlineAdmin(admin.ModelAdmin):
    list_display = ("title", "due", "reward_xp")
    inlines = [QuestInline]


admin.site.register(Profile)