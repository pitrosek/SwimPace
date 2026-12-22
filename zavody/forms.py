import csv
import io
import re
from decimal import Decimal

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.db import transaction
from django.core.exceptions import ValidationError
from django.core.validators import EmailValidator
from django.forms import BaseInlineFormSet, formset_factory, inlineformset_factory
from django.utils import timezone
from django.utils.text import slugify

from .models import (
    Disciplina,
    DisciplinyZavodu,
    Klub,
    Mesto,
    StavDochazky,
    PohlaviOsoby,
    ProfilUctu,
    StavVysledku,
    Stat,
    Trener,
    TreneriKlubu,
    Trenink,
    VekovaKategorie,
    Zavod,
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
            zacatek_pusobeni__lte=timezone.localdate(),
            konec_pusobeni__isnull=True,
            klub__je_aktivni=True,
        ).values("klub_id")
        self.fields["klub"].queryset = Klub.objects.filter(pk__in=active_club_ids)


class KlubovyTerminFormMixin:
    klub = forms.ModelChoiceField(label="Klub", queryset=Klub.objects.none())
    zacatek = forms.DateTimeField(
        label="Začátek",
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local"},
            format="%Y-%m-%dT%H:%M",
        ),
    )
    konec = forms.DateTimeField(
        label="Konec",
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local"},
            format="%Y-%m-%dT%H:%M",
        ),
    )

    def __init__(self, *args, active_clubs, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["klub"].queryset = active_clubs

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get("zacatek")
        end = cleaned_data.get("konec")
        if start and end and end <= start:
            self.add_error("konec", "Konec musí následovat po začátku.")
        return cleaned_data


class VytvoritZavodForm(KlubovyTerminFormMixin, forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["klub"].disabled = True

    class Meta:
        model = Zavod
        fields = (
            "klub",
            "nazev",
            "zacatek",
            "konec",
            "misto",
            "delka_bazenu_m",
            "popis",
        )
        widgets = {
            "popis": forms.Textarea(attrs={"rows": 3}),
        }
        labels = {
            "nazev": "Název závodu",
            "misto": "Místo",
            "delka_bazenu_m": "Délka bazénu (m)",
            "popis": "Popis",
        }


class DisciplinyZavoduForm(forms.ModelForm):
    class Meta:
        model = DisciplinyZavodu
        fields = (
            "disciplina",
            "vekova_kategorie",
            "kategorie_pohlavi",
            "poradi",
            "cislo_discipliny",
            "planovany_zacatek",
        )
        labels = {
            "disciplina": "Disciplína",
            "vekova_kategorie": "Věková kategorie",
            "kategorie_pohlavi": "Kategorie pohlaví",
            "poradi": "Pořadí",
            "cislo_discipliny": "Číslo disciplíny",
            "planovany_zacatek": "Plánovaný začátek",
        }
        widgets = {
            "planovany_zacatek": forms.DateTimeInput(
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["disciplina"].queryset = Disciplina.objects.filter(
            je_aktivni=True
        ).order_by("nazev")
        self.fields["vekova_kategorie"].queryset = VekovaKategorie.objects.order_by(
            "nazev"
        )

    def _get_validation_exclusions(self):
        exclude = super()._get_validation_exclusions()
        exclude.add("poradi")
        return exclude


class DisciplinyZavoduFormSetBase(BaseInlineFormSet):
    protected_fields = (
        "disciplina",
        "vekova_kategorie",
        "kategorie_pohlavi",
    )

    def clean(self):
        super().clean()
        if any(self.errors):
            return

        seen_orders = set()
        seen_categories = set()
        for form in self.forms:
            if not form.cleaned_data:
                continue

            if form.instance.pk:
                discipline = DisciplinyZavodu.objects.get(pk=form.instance.pk)
                has_registrations_or_results = (
                    discipline.registrace.exists() or discipline.casti.exists()
                )
                if has_registrations_or_results:
                    if form.cleaned_data.get("DELETE"):
                        form.add_error(
                            None,
                            "Disciplínu s přihláškami nebo výsledky nelze odstranit.",
                        )
                        continue

                    if any(
                        form.cleaned_data.get(field) != getattr(discipline, field)
                        for field in self.protected_fields
                    ):
                        form.add_error(
                            None,
                            "Disciplínu ani její věkovou či pohlavní kategorii nelze "
                            "měnit, pokud už má přihlášky nebo výsledky.",
                        )

            if form.cleaned_data.get("DELETE"):
                continue

            order = form.cleaned_data["poradi"]
            if order in seen_orders:
                form.add_error("poradi", "Pořadí disciplíny musí být jedinečné.")
            seen_orders.add(order)

            category = (
                form.cleaned_data["disciplina"],
                form.cleaned_data["vekova_kategorie"],
                form.cleaned_data["kategorie_pohlavi"],
            )
            if category in seen_categories:
                form.add_error(
                    None,
                    "Tato disciplína a kategorie už jsou v závodě uvedené.",
                )
            seen_categories.add(category)

        if not any(
            form.cleaned_data and not form.cleaned_data.get("DELETE")
            for form in self.forms
        ):
            raise ValidationError("Závod musí obsahovat alespoň jednu disciplínu.")


DisciplinyZavoduFormSet = inlineformset_factory(
    Zavod,
    DisciplinyZavodu,
    form=DisciplinyZavoduForm,
    formset=DisciplinyZavoduFormSetBase,
    extra=0,
    can_delete=True,
    min_num=1,
    validate_min=False,
    max_num=50,
)


class VytvoritTreninkForm(KlubovyTerminFormMixin, forms.ModelForm):
    class Meta:
        model = Trenink
        fields = ("klub", "nazev", "zacatek", "konec", "misto", "popis", "plan")
        widgets = {
            "popis": forms.Textarea(attrs={"rows": 3}),
            "plan": forms.Textarea(
                attrs={
                    "rows": 8,
                    "placeholder": "Např. 400 m rozplavání\n8 × 100 m kraul\n200 m vyplavání",
                }
            ),
        }
        labels = {
            "nazev": "Název tréninku",
            "misto": "Místo / bazén",
            "popis": "Popis",
            "plan": "Plán tréninku",
        }


class SkutecnyPrubehTreninkuForm(forms.ModelForm):
    class Meta:
        model = Trenink
        fields = ("skutecny_prubeh",)
        labels = {"skutecny_prubeh": "Skutečný průběh tréninku"}
        widgets = {
            "skutecny_prubeh": forms.Textarea(
                attrs={
                    "rows": 6,
                    "placeholder": "Co se skutečně odplavalo? Zapište série a případné změny oproti plánu.",
                }
            ),
        }


class DochazkaTreninkuForm(forms.Form):
    plavec_id = forms.IntegerField(widget=forms.HiddenInput)
    stav = forms.ChoiceField(
        label="Skutečná účast",
        choices=(
            ("", "Zatím nezaznamenáno"),
            (StavDochazky.PRITOMEN, "Přítomen"),
            (StavDochazky.NEPRITOMEN, "Nepřítomen"),
            (StavDochazky.OMLUVEN, "Omluven"),
        ),
    )


class BaseDochazkaTreninkuFormSet(forms.BaseFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return

        swimmer_ids = [
            form.cleaned_data["plavec_id"]
            for form in self.forms
            if form.cleaned_data
        ]
        if len(swimmer_ids) != len(set(swimmer_ids)):
            raise forms.ValidationError("Plavec může být uveden pouze jednou.")


DochazkaTreninkuFormSet = formset_factory(
    DochazkaTreninkuForm,
    formset=BaseDochazkaTreninkuFormSet,
    extra=0,
    max_num=500,
    validate_max=True,
)


def _parse_time_to_hundredths(time_text):
    time_text = (time_text or "").strip()
    if not time_text:
        return None

    match = re.fullmatch(
        r"(?:(\d+):)?([0-5]?\d)(?:[.,](\d{1,2}))?",
        time_text,
    )
    if not match:
        raise forms.ValidationError("Čas zadejte například jako 1:04.37.")

    minutes = int(match.group(1) or 0)
    seconds = int(match.group(2))
    fraction = (match.group(3) or "").ljust(2, "0")
    return (minutes * 60 + seconds) * 100 + int(fraction or 0)


class UdajePrihlaskyForm(forms.Form):
    cislo_rozplavby = forms.IntegerField(
        label="Rozplavba",
        required=False,
        min_value=1,
    )
    cas = forms.CharField(
        label="Přihlášený čas",
        required=False,
        max_length=20,
        help_text="Např. 1:04.37 (minuty:sekundy.setiny).",
    )

    def clean_cas(self):
        return _parse_time_to_hundredths(self.cleaned_data["cas"])


class VysledekZavoduForm(forms.Form):
    registrace_id = forms.IntegerField(widget=forms.HiddenInput)
    stav = forms.ChoiceField(
        label="Stav",
        choices=StavVysledku.choices,
        initial=StavVysledku.PLATNY,
    )
    cas = forms.CharField(
        label="Čas",
        required=False,
        max_length=20,
        help_text="Např. 1:04.37 (minuty:sekundy.setiny).",
    )
    umisteni = forms.IntegerField(label="Umístění", required=False, min_value=1)
    body = forms.DecimalField(
        label="Body",
        required=False,
        max_digits=7,
        decimal_places=2,
        min_value=Decimal("0"),
        max_value=Decimal("99999"),
    )
    poznamka = forms.CharField(
        label="Poznámka",
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
    )

    def clean(self):
        cleaned_data = super().clean()
        result_status = cleaned_data.get("stav")
        hundredths = None
        try:
            hundredths = _parse_time_to_hundredths(cleaned_data.get("cas"))
        except forms.ValidationError as error:
            self.add_error("cas", error)
        if result_status == StavVysledku.PLATNY and hundredths is None:
            if not self.has_error("cas"):
                self.add_error("cas", "U platného výsledku je nutné zadat čas.")
        cleaned_data["cas_setiny"] = hundredths
        return cleaned_data


VysledekZavoduFormSet = formset_factory(
    VysledekZavoduForm,
    extra=0,
    max_num=500,
    validate_max=True,
)


class ImportPlavcuCsvForm(forms.Form):
    klub = forms.ModelChoiceField(label="Klub", queryset=Klub.objects.none())
    csv_soubor = forms.FileField(
        label="CSV soubor",
        help_text="Soubor musí být ve formátu UTF-8 nebo UTF-8 s BOM, nejvýše 1 MB.",
    )

    MAX_FILE_SIZE = 1_000_000
    MAX_ROWS = 500
    REQUIRED_COLUMNS = {"jmeno", "prijmeni", "rok_narozeni", "pohlavi"}
    ALLOWED_COLUMNS = REQUIRED_COLUMNS | {
        "uzivatelske_jmeno",
        "email",
    }

    def __init__(self, *args, active_clubs, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["klub"].queryset = active_clubs

    def clean_csv_soubor(self):
        uploaded_file = self.cleaned_data["csv_soubor"]
        if uploaded_file.size > self.MAX_FILE_SIZE:
            raise forms.ValidationError("CSV soubor může mít nejvýše 1 MB.")
        return uploaded_file

    def parse_rows(self):
        uploaded_file = self.cleaned_data["csv_soubor"]
        try:
            content = uploaded_file.read().decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise forms.ValidationError(
                "Soubor není v kódování UTF-8. Uložte jej prosím jako CSV UTF-8."
            ) from error

        if "\x00" in content:
            raise forms.ValidationError("Soubor obsahuje neplatné znaky.")

        sample = content[:8192]
        try:
            delimiter = csv.Sniffer().sniff(sample, delimiters=";,").delimiter
        except csv.Error:
            delimiter = ";" if sample.count(";") > sample.count(",") else ","

        try:
            reader = csv.DictReader(io.StringIO(content), delimiter=delimiter, strict=True)
            raw_headers = reader.fieldnames
            if not raw_headers:
                raise forms.ValidationError("CSV soubor je prázdný nebo nemá záhlaví.")
            headers = [self._normalize_header(header) for header in raw_headers]
            if len(headers) != len(set(headers)):
                raise forms.ValidationError("CSV obsahuje duplicitní sloupce.")
            missing = self.REQUIRED_COLUMNS - set(headers)
            if missing:
                raise forms.ValidationError(
                    "V CSV chybí povinné sloupce: "
                    + ", ".join(sorted(missing))
                    + "."
                )
            unknown = set(headers) - self.ALLOWED_COLUMNS
            if unknown:
                raise forms.ValidationError(
                    "CSV obsahuje nepodporované sloupce: "
                    + ", ".join(sorted(unknown))
                    + "."
                )

            raw_rows = list(reader)
            normalized_rows = [
                {
                    self._normalize_header(key): (value or "").strip()
                    for key, value in raw_row.items()
                    if key is not None
                }
                for raw_row in raw_rows
            ]
            rows = []
            errors = []
            reserved_usernames = {
                row["uzivatelske_jmeno"].casefold()
                for row in normalized_rows
                if row.get("uzivatelske_jmeno")
            }
            seen_usernames = set()

            for row_number, (raw_row, row) in enumerate(
                zip(raw_rows, normalized_rows),
                start=2,
            ):
                if row_number - 1 > self.MAX_ROWS:
                    errors.append(
                        {
                            "row": row_number,
                            "message": "Import může obsahovat nejvýše 500 plavců.",
                        }
                    )
                    break
                if None in raw_row:
                    errors.append(
                        {"row": row_number, "message": "Řádek obsahuje více hodnot než záhlaví."}
                    )
                    continue
                cleaned_row, row_errors = self._clean_row(
                    row,
                    row_number,
                    reserved_usernames,
                    seen_usernames,
                )
                if row_errors:
                    errors.extend(row_errors)
                else:
                    rows.append(cleaned_row)
        except csv.Error as error:
            raise forms.ValidationError(
                "CSV soubor obsahuje chybný formát."
            ) from error

        if not rows and not errors:
            raise forms.ValidationError("CSV neobsahuje žádné řádky s plavci.")
        return rows, errors

    @staticmethod
    def _normalize_header(value):
        return re.sub(r"\s+", "_", (value or "").strip().lower())

    @staticmethod
    def _clean_row(row, row_number, reserved_usernames, seen_usernames):
        errors = []
        first_name = row.get("jmeno", "")
        last_name = row.get("prijmeni", "")
        if not first_name or len(first_name) > 150:
            errors.append("Jméno je povinné a může mít nejvýše 150 znaků.")
        if not last_name or len(last_name) > 150:
            errors.append("Příjmení je povinné a může mít nejvýše 150 znaků.")

        try:
            year = int(row.get("rok_narozeni", ""))
            if not 1900 <= year <= 2100:
                raise ValueError
        except ValueError:
            year = None
            errors.append("Rok narození musí být celé číslo v rozsahu 1900 až 2100.")

        gender_value = row.get("pohlavi", "").casefold()
        gender = {
            "muz": "muz",
            "muž": "muz",
            "zena": "zena",
            "žena": "zena",
            "neuvedeno": "neuvedeno",
        }.get(gender_value)
        if gender is None:
            errors.append("Pohlaví musí být muž, žena nebo neuvedeno.")

        email = row.get("email", "")
        if email:
            if len(email) > 254:
                errors.append("E-mail může mít nejvýše 254 znaků.")
            try:
                EmailValidator()(email)
            except ValidationError:
                errors.append("E-mail nemá platný formát.")

        username = row.get("uzivatelske_jmeno", "")
        if username:
            try:
                User._meta.get_field("username").clean(username, None)
            except ValidationError:
                errors.append("Uživatelské jméno má neplatný formát.")
            if username[0] in "=+-@":
                errors.append("Uživatelské jméno nesmí začínat znakem =, +, - ani @.")
            username_key = username.casefold()
            if username_key in seen_usernames or User.objects.filter(username=username).exists():
                errors.append("Uživatelské jméno už existuje.")
            seen_usernames.add(username_key)
        else:
            username = ImportPlavcuCsvForm._generate_username(
                first_name,
                last_name,
                reserved_usernames | seen_usernames,
            )
            seen_usernames.add(username.casefold())

        if errors:
            return None, [{"row": row_number, "message": error} for error in errors]

        return {
            "username": username,
            "first_name": first_name,
            "last_name": last_name,
            "email": email,
            "year": year,
            "gender": gender,
            "source_row": row_number,
        }, []

    @staticmethod
    def _generate_username(first_name, last_name, reserved_usernames):
        base = f"{slugify(first_name)}.{slugify(last_name)}".strip(".") or "plavec"
        base = base[:140]
        candidate = base
        suffix = 2
        while (
            candidate.casefold() in reserved_usernames
            or User.objects.filter(username=candidate).exists()
        ):
            candidate = f"{base[:145 - len(str(suffix))]}.{suffix}"
            suffix += 1
        return candidate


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
