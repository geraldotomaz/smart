from django import forms
from django.contrib.auth.forms import UserCreationForm

from tutor.models import Student


class SignupForm(UserCreationForm):
    first_name = forms.CharField(label="Name", max_length=150)
    schooling = forms.ChoiceField(label="Schooling", choices=Student.SCHOOLING)

    class Meta(UserCreationForm.Meta):
        fields = ("username", "first_name")
