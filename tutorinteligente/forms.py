from django import forms
from django.contrib.auth.forms import UserCreationForm

from tutorinteligente.models import Estudante


class CadastroForm(UserCreationForm):
    first_name = forms.CharField(label="Nome", max_length=150)
    escolaridade = forms.ChoiceField(label="Escolaridade", choices=Estudante.ESCOLARIDADES)

    class Meta(UserCreationForm.Meta):
        fields = ("username", "first_name")
