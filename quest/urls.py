from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("welcome/", views.welcome_pet, name="welcome_pet"),
    path("welcome/you/", views.welcome_you, name="welcome_you"),
    path("deadline/new/", views.deadline_add, name="deadline_add"),
    path("profile/", views.profile, name="profile"),
]