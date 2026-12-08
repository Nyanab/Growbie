from django import forms

from .models import Profile

from datetime import datetime

from django.utils import timezone


class PetNameForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["pet_name"]

    def clean_pet_name(self):
        name = self.cleaned_data["pet_name"].strip()
        if not name:
            raise forms.ValidationError("Give your pet a name first.")
        return name


class YouForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["display_name", "avatar"]

    def clean_display_name(self):
        name = self.cleaned_data["display_name"].strip()
        if not name:
            raise forms.ValidationError("Tell us what to call you.")
        return name

    def clean_avatar(self):
        img = self.cleaned_data.get("avatar")
        if img and getattr(img, "size", 0) > 5 * 1024 * 1024:
            raise forms.ValidationError("Image must be under 5 MB.")
        return img


class DeadlineForm(forms.Form):
    title = forms.CharField(label="Name", max_length=100,
                            widget=forms.TextInput(attrs={"placeholder": "Calculus Quiz Tomorrow"}))
    date = forms.DateField(label="Date",
                           widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    time = forms.TimeField(label="Hour",
                           widget=forms.TimeInput(format="%H:%M", attrs={"type": "time"}))
    materi = forms.CharField(label="What is the task about?", max_length=1000,
                             widget=forms.Textarea(attrs={"rows": 4,
                                                          "placeholder": "Limits, derivatives, integrals, area under the curve..."}))
    
    def clean(self):
        cd = super().clean()
        if cd.get("date") and cd.get("time"):
            due = timezone.make_aware(datetime.combine(cd["date"], cd["time"]))
            if due <= timezone.now():
                raise forms.ValidationError("That time has already passed. Pick a future date and time.")
            cd["due"] = due
        return cd