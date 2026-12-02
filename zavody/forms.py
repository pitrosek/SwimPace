from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Klub, PohlaviOsoby, TreneriKlubu


class VytvoritPlavceForm(UserCreationForm):
    first_name = forms.CharField(label="Jméno", max_length=150)
    last_name = forms.CharField(label="Příjmení", max_length=150)
    email = forms.EmailField(label="E-mail", required=False)
    rok_narozeni = forms.IntegerField(label="Rok narození", min_value=1900, max_value=2100)
    pohlavi = forms.ChoiceField(label="Pohlaví", choices=PohlaviOsoby.choices)
    klub = forms.ModelChoiceField(label="Klub", queryset=Klub.objects.none())

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email")

    def __init__(self, *args, trener, **kwargs):
        super().__init__(*args, **kwargs)
        active_club_ids = TreneriKlubu.objects.filter(
            trener=trener,
            je_aktivni=True,
            konec_pusobeni__isnull=True,
            klub__je_aktivni=True,
        ).values("klub_id")
        self.fields["klub"].queryset = Klub.objects.filter(pk__in=active_club_ids)
