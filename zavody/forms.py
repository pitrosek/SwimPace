from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone

from .models import (
    Klub,
    Mesto,
    PohlaviOsoby,
    ProfilUctu,
    Stat,
    Trener,
    TreneriKlubu,
)


class DocasneHesloFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Uživatelské jméno"
        self.fields["username"].help_text = (
            "Nejvýše 150 znaků. Použijte písmena, číslice a znaky @, ., +, -, _."
        )
        self.fields["password1"].label = "Dočasné heslo"
        self.fields["password1"].help_text = (
            "Alespoň 8 znaků; nesmí být běžné, pouze číselné ani příliš podobné "
            "ostatním údajům účtu. Při prvním přihlášení si uživatel nastaví vlastní heslo."
        )
        self.fields["password2"].label = "Potvrzení dočasného hesla"
        self.fields["password2"].help_text = "Zadejte stejné dočasné heslo ještě jednou."


class VytvoritPlavceForm(DocasneHesloFormMixin, UserCreationForm):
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


class VytvoritKlubForm(forms.Form):
    nazev = forms.CharField(label="Název klubu", max_length=150)
    stat_kod = forms.CharField(label="Kód státu", max_length=3, min_length=3)
    stat_nazev = forms.CharField(label="Stát", max_length=100)
    mesto_nazev = forms.CharField(label="Město", max_length=100)
    datum_zalozeni = forms.DateField(
        label="Datum založení",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    popis = forms.CharField(label="Popis", required=False, widget=forms.Textarea)

    def clean_stat_kod(self):
        return self.cleaned_data["stat_kod"].strip().upper()

    def clean_stat_nazev(self):
        return self.cleaned_data["stat_nazev"].strip()

    def clean_mesto_nazev(self):
        return self.cleaned_data["mesto_nazev"].strip()

    def clean_nazev(self):
        return self.cleaned_data["nazev"].strip()

    def clean(self):
        cleaned_data = super().clean()
        code = cleaned_data.get("stat_kod")
        name = cleaned_data.get("stat_nazev")
        city_name = cleaned_data.get("mesto_nazev")
        club_name = cleaned_data.get("nazev")
        if code and name:
            country_by_code = Stat.objects.filter(kod=code).first()
            if country_by_code and country_by_code.nazev != name:
                self.add_error(
                    "stat_nazev",
                    "Tento kód státu už je použit pro jiný název.",
                )

            country_by_name = Stat.objects.filter(nazev=name).first()
            if country_by_name and country_by_name.kod != code:
                self.add_error(
                    "stat_kod",
                    "Tento název státu už je uložen s jiným kódem.",
                )

            if city_name and club_name and not self.errors:
                if Klub.objects.filter(
                    nazev=club_name,
                    mesto__nazev=city_name,
                    mesto__stat__kod=code,
                ).exists():
                    self.add_error(
                        "nazev",
                        "Klub se stejným názvem už v tomto městě existuje.",
                    )

        return cleaned_data

    @transaction.atomic
    def save(self, creator):
        country, _ = Stat.objects.get_or_create(
            kod=self.cleaned_data["stat_kod"],
            defaults={"nazev": self.cleaned_data["stat_nazev"]},
        )
        city, _ = Mesto.objects.get_or_create(
            stat=country,
            nazev=self.cleaned_data["mesto_nazev"].strip(),
        )
        return Klub.objects.create(
            mesto=city,
            vytvoril_uzivatel=creator,
            nazev=self.cleaned_data["nazev"].strip(),
            datum_zalozeni=self.cleaned_data["datum_zalozeni"],
            popis=self.cleaned_data["popis"].strip(),
        )


class VytvoritTreneraForm(DocasneHesloFormMixin, UserCreationForm):
    first_name = forms.CharField(label="Jméno", max_length=150)
    last_name = forms.CharField(label="Příjmení", max_length=150)
    email = forms.EmailField(label="E-mail", required=False)
    pohlavi = forms.ChoiceField(
        label="Pohlaví",
        choices=(("", "---------"), *PohlaviOsoby.choices),
        required=False,
    )
    klub = forms.ModelChoiceField(
        label="Přiřadit ke klubu",
        queryset=Klub.objects.none(),
        required=False,
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["klub"].queryset = Klub.objects.filter(je_aktivni=True)

    @transaction.atomic
    def save(self, creator):
        user = super().save(commit=False)
        user.save()
        ProfilUctu.objects.create(
            uzivatel=user,
            vytvoril_uzivatel=creator,
            vyzaduje_zmenu_hesla=True,
        )
        trener = Trener.objects.create(
            uzivatel=user,
            pohlavi=self.cleaned_data["pohlavi"],
        )
        club = self.cleaned_data["klub"]
        if club:
            TreneriKlubu.objects.create(
                klub=club,
                trener=trener,
                priradil_uzivatel=creator,
                zacatek_pusobeni=timezone.localdate(),
            )
        return trener


class PriraditTreneraForm(forms.Form):
    trener = forms.ModelChoiceField(
        label="Trenér",
        queryset=Trener.objects.none(),
    )
    klub = forms.ModelChoiceField(
        label="Klub",
        queryset=Klub.objects.none(),
    )
    zacatek_pusobeni = forms.DateField(
        label="Začátek působení",
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={"type": "date"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["trener"].queryset = Trener.objects.select_related("uzivatel").order_by(
            "uzivatel__last_name",
            "uzivatel__first_name",
        )
        self.fields["klub"].queryset = Klub.objects.filter(je_aktivni=True)

    def clean(self):
        cleaned_data = super().clean()
        trener = cleaned_data.get("trener")
        klub = cleaned_data.get("klub")
        start = cleaned_data.get("zacatek_pusobeni")
        if not trener or not klub or not start:
            return cleaned_data

        if TreneriKlubu.objects.filter(
            trener=trener,
            klub=klub,
            je_aktivni=True,
            konec_pusobeni__isnull=True,
        ).exists():
            raise forms.ValidationError("Tento trenér už má v klubu aktivní působení.")

        if TreneriKlubu.objects.filter(
            trener=trener,
            klub=klub,
            zacatek_pusobeni=start,
        ).exists():
            raise forms.ValidationError("Pro toto datum už působení trenéra existuje.")

        return cleaned_data

    def save(self, assigned_by):
        return TreneriKlubu.objects.create(
            trener=self.cleaned_data["trener"],
            klub=self.cleaned_data["klub"],
            priradil_uzivatel=assigned_by,
            zacatek_pusobeni=self.cleaned_data["zacatek_pusobeni"],
        )
