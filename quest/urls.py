
from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("welcome/", views.welcome_pet, name="welcome_pet"),
    path("welcome/you/", views.welcome_you, name="welcome_you"),
    path("deadline/new/", views.deadline_add, name="deadline_add"),
    path("deadlines/", views.deadline_list, name="deadline_list"),
    path("deadline/<int:pk>/", views.deadline_detail, name="deadline_detail"),
    path("deadline/<int:pk>/quest/<int:quest_id>/toggle/", views.toggle_quest, name="toggle_quest"),
    path("profile/", views.profile, name="profile"),
    path("pet/", views.pet, name="pet"),
    path("pet/feed/", views.feed_pet, name="feed_pet"),
    path("profile/reset/", views.reset_data, name="reset_data"),
]
