import csv
import io
from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (
    CastZavodu,
    ClenstviKlubu,
    Disciplina,
    DisciplinyZavodu,
    Dochazka,
    Klub,
    Mesto,
    OdpovedNaTrenink,
    OdpovedUcastiTreninku,
    Plavec,
    ProfilUctu,
    Registrace,
    StavRegistrace,
    StavClenstvi,
    StavDochazky,
    StavVysledku,
    Stat,
    Trener,
    TreneriKlubu,
    Trenink,
    TypCastiZavodu,
    VekovaKategorie,
    Vysledek,
    Zavod,
)


class PrivateSwimmerAccountTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username="admin")
        self.trainer_user = User.objects.create_user(
            username="coach",
            password="CoachPassword-915!",
            first_name="Jan",
            last_name="Trenér",
        )
        self.trainer = Trener.objects.create(uzivatel=self.trainer_user)
        country = Stat.objects.create(kod="CZE", nazev="Česko")
        city = Mesto.objects.create(stat=country, nazev="Praha")
        self.club = Klub.objects.create(
            mesto=city,
            vytvoril_uzivatel=self.admin,
            nazev="Plavecký klub",
            datum_zalozeni=date(2000, 5, 1),
            popis="Klubový popis",
        )
        TreneriKlubu.objects.create(
            klub=self.club,
            trener=self.trainer,
            priradil_uzivatel=self.admin,
            zacatek_pusobeni=date.today(),
        )
        self.client.force_login(self.trainer_user)

    def swimmer_form_data(self, **overrides):
        data = {
            "username": "swimmer",
            "first_name": "Eva",
            "last_name": "Plavcová",
            "email": "eva@example.com",
            "rok_narozeni": 2012,
            "pohlavi": "zena",
            "klub": self.club.pk,
            "password1": "Strong-Temporary-Password-915!",
            "password2": "Strong-Temporary-Password-915!",
        }
        data.update(overrides)
        return data

    def race_discipline_form_data(self):
        discipline, _ = Disciplina.objects.get_or_create(
            kod="volny-zpusob-100",
            defaults={
                "nazev": "100 m volný způsob",
                "styl": "volny_zpusob",
                "delka_m": 100,
                "typ": "individualni",
            },
        )
        age_category, _ = VekovaKategorie.objects.get_or_create(
            kod="test-open",
            defaults={"nazev": "Bez věkového omezení"},
        )
        return {
            "discipliny-TOTAL_FORMS": 1,
            "discipliny-INITIAL_FORMS": 0,
            "discipliny-MIN_NUM_FORMS": 1,
            "discipliny-MAX_NUM_FORMS": 50,
            "discipliny-0-disciplina": discipline.pk,
            "discipliny-0-vekova_kategorie": age_category.pk,
            "discipliny-0-kategorie_pohlavi": "otevrena",
            "discipliny-0-poradi": 1,
            "discipliny-0-cislo_discipliny": "",
            "discipliny-0-planovany_zacatek": "",
        }

    def race_edit_form_data(self, race, disciplines):
        data = {
            "klub": race.klub_id,
            "nazev": race.nazev,
            "zacatek": timezone.localtime(race.zacatek).strftime("%Y-%m-%dT%H:%M"),
            "konec": timezone.localtime(race.konec).strftime("%Y-%m-%dT%H:%M"),
            "misto": race.misto,
            "delka_bazenu_m": race.delka_bazenu_m,
            "popis": race.popis,
            "discipliny-TOTAL_FORMS": len(disciplines),
            "discipliny-INITIAL_FORMS": len(disciplines),
            "discipliny-MIN_NUM_FORMS": 1,
            "discipliny-MAX_NUM_FORMS": 50,
        }
        for index, discipline in enumerate(disciplines):
            data.update(
                {
                    f"discipliny-{index}-id": discipline.pk,
                    f"discipliny-{index}-disciplina": discipline.disciplina_id,
                    f"discipliny-{index}-vekova_kategorie": (
                        discipline.vekova_kategorie_id
                    ),
                    f"discipliny-{index}-kategorie_pohlavi": (
                        discipline.kategorie_pohlavi
                    ),
                    f"discipliny-{index}-poradi": discipline.poradi,
                    f"discipliny-{index}-cislo_discipliny": (
                        discipline.cislo_discipliny or ""
                    ),
                    f"discipliny-{index}-planovany_zacatek": (
                        timezone.localtime(discipline.planovany_zacatek).strftime(
                            "%Y-%m-%dT%H:%M"
                        )
                        if discipline.planovany_zacatek
                        else ""
                    ),
                }
            )
        return data

    def test_seeded_catalog_contains_individual_events_and_age_ranges(self):
        self.assertEqual(
            Disciplina.objects.filter(typ="individualni", je_aktivni=True).count(),
            17,
        )
        self.assertFalse(Disciplina.objects.filter(typ="stafeta").exists())
        self.assertTrue(
            Disciplina.objects.filter(
                kod="volny-zpusob-100",
                nazev="100 m volný způsob",
                delka_m=100,
            ).exists()
        )
        self.assertTrue(
            Disciplina.objects.filter(
                kod="polohovy-zavod-400",
                nazev="400 m polohový závod",
            ).exists()
        )
        expected_age_categories = {
            "Mladší žactvo (10 let)": (10, 10),
            "Mladší žactvo (11–12 let)": (11, 12),
            "Starší žactvo (13–14 let)": (13, 14),
            "Mladší junioři (15–16 let)": (15, 16),
            "Starší junioři (17–18 let)": (17, 18),
            "Dospělí / open (19+, bez horní hranice)": (19, None),
            "Masters (25–29 let)": (25, 29),
            "Masters (100+ let)": (100, None),
        }
        for name, age_range in expected_age_categories.items():
            with self.subTest(category=name):
                category = VekovaKategorie.objects.get(nazev=name)
                self.assertEqual(
                    (category.minimalni_vek, category.maximalni_vek),
                    age_range,
                )

    def test_race_form_starts_with_one_discipline_row(self):
        response = self.client.get(reverse("create_race"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["discipline_formset"].forms), 1)
        self.assertContains(response, "Přidat další disciplínu")

    def test_trainer_creates_swimmer_and_active_club_membership(self):
        response = self.client.post(
            reverse("create_swimmer"),
            self.swimmer_form_data(),
        )

        self.assertRedirects(response, reverse("create_swimmer"))
        user = User.objects.get(username="swimmer")
        swimmer = Plavec.objects.get(uzivatel=user)
        membership = ClenstviKlubu.objects.get(plavec=swimmer)
        account_profile = ProfilUctu.objects.get(uzivatel=user)

        self.assertEqual(membership.klub, self.club)
        self.assertEqual(membership.vytvoril_trener, self.trainer)
        self.assertEqual(membership.stav, StavClenstvi.AKTIVNI)
        self.assertEqual(membership.zacatek_clenstvi, date.today())
        self.assertEqual(account_profile.vytvoril_uzivatel, self.trainer_user)
        self.assertTrue(account_profile.vyzaduje_zmenu_hesla)

    def test_membership_validation_rejects_overlaps_but_allows_adjacent_history(self):
        swimmer_user = User.objects.create_user(username="membership-interval-swimmer")
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        today = timezone.localdate()
        existing_membership = ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.UKONCENE,
            zacatek_clenstvi=today - timedelta(days=30),
            konec_clenstvi=today,
        )
        overlapping_membership = ClenstviKlubu(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=today,
        )
        with self.assertRaises(DjangoValidationError) as error:
            overlapping_membership.full_clean()
        self.assertIn("zacatek_clenstvi", error.exception.message_dict)

        adjacent_membership = ClenstviKlubu(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=today + timedelta(days=1),
        )
        adjacent_membership.full_clean()

        existing_membership.full_clean()

    def test_csv_import_previews_then_downloads_temporary_credentials_once(self):
        uploaded_file = SimpleUploadedFile(
            "plavci.csv",
            (
                "jmeno;prijmeni;rok_narozeni;pohlavi;email\n"
                "Eva;Plavcová;2012;zena;eva@example.com\n"
                "Jan;Nový;2011;muz;jan@example.com\n"
                "Chybný;Řádek;blbě;zena;\n"
            ).encode("utf-8"),
            content_type="text/csv",
        )
        preview_response = self.client.post(
            reverse("create_swimmer"),
            {
                "action": "preview_csv",
                "klub": self.club.pk,
                "csv_soubor": uploaded_file,
            },
        )

        self.assertEqual(preview_response.status_code, 200)
        preview = preview_response.context["csv_preview"]
        self.assertEqual(preview["valid_count"], 2)
        self.assertEqual(len(preview["errors"]), 1)
        self.assertContains(preview_response, "Rok narození musí být celé číslo")
        self.assertFalse(User.objects.filter(username="eva.plavcova").exists())
        self.assertNotIn("password", str(self.client.session["swimmer_csv_import_preview"]))

        credentials_response = self.client.post(
            reverse("create_swimmer"),
            {
                "action": "confirm_csv",
                "import_id": preview["id"],
            },
        )

        self.assertEqual(credentials_response.status_code, 200)
        self.assertEqual(credentials_response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("attachment;", credentials_response["Content-Disposition"])
        credentials = list(
            csv.DictReader(
                io.StringIO(credentials_response.content.decode("utf-8-sig")),
                delimiter=";",
            )
        )
        self.assertEqual(len(credentials), 2)
        self.assertEqual(credentials[0]["uzivatelske_jmeno"], "eva.plavcova")
        self.assertTrue(credentials[0]["docasne_heslo"].startswith("Sw!"))

        swimmer_user = User.objects.get(username="eva.plavcova")
        self.assertTrue(swimmer_user.check_password(credentials[0]["docasne_heslo"]))
        self.assertTrue(
            ProfilUctu.objects.get(uzivatel=swimmer_user).vyzaduje_zmenu_hesla
        )
        swimmer = Plavec.objects.get(uzivatel=swimmer_user)
        membership = ClenstviKlubu.objects.get(plavec=swimmer)
        self.assertEqual(membership.klub, self.club)
        self.assertEqual(membership.vytvoril_trener, self.trainer)
        self.assertEqual(swimmer.rok_narozeni, 2012)
        self.assertEqual(swimmer.pohlavi, "zena")

        repeated_response = self.client.post(
            reverse("create_swimmer"),
            {
                "action": "confirm_csv",
                "import_id": preview["id"],
            },
        )
        self.assertRedirects(repeated_response, reverse("create_swimmer"))
        self.assertEqual(User.objects.filter(username__in=[
            credential["uzivatelske_jmeno"] for credential in credentials
        ]).count(), 2)

    def test_csv_import_rejects_clubs_outside_active_trainer_assignments(self):
        other_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Nepřiřazený klub",
        )
        uploaded_file = SimpleUploadedFile(
            "plavci.csv",
            b"jmeno;prijmeni;rok_narozeni;pohlavi\nEva;Plavcova;2012;zena\n",
            content_type="text/csv",
        )

        response = self.client.post(
            reverse("create_swimmer"),
            {
                "action": "preview_csv",
                "klub": other_club.pk,
                "csv_soubor": uploaded_file,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["csv_preview"])
        self.assertTrue(response.context["csv_form"].errors)
        self.assertFalse(User.objects.filter(username="eva.plavcova").exists())

    def test_csv_import_rejects_non_utf8_file(self):
        uploaded_file = SimpleUploadedFile(
            "plavci.csv",
            b"jmeno;prijmeni;rok_narozeni;pohlavi\nEva;Plavcova;2012;zena\n\xff",
            content_type="text/csv",
        )

        response = self.client.post(
            reverse("create_swimmer"),
            {
                "action": "preview_csv",
                "klub": self.club.pk,
                "csv_soubor": uploaded_file,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Soubor není v kódování UTF-8")
        self.assertFalse(User.objects.filter(username="eva.plavcova").exists())

    def test_csv_import_rejects_files_over_one_megabyte(self):
        uploaded_file = SimpleUploadedFile(
            "plavci.csv",
            b"x" * 1_000_001,
            content_type="text/csv",
        )

        response = self.client.post(
            reverse("create_swimmer"),
            {
                "action": "preview_csv",
                "klub": self.club.pk,
                "csv_soubor": uploaded_file,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "CSV soubor může mít nejvýše 1 MB.")
        self.assertIsNone(response.context["csv_preview"])
        self.assertFalse(Plavec.objects.exists())

    def test_csv_import_rechecks_club_permission_before_creating_accounts(self):
        uploaded_file = SimpleUploadedFile(
            "plavci.csv",
            b"jmeno;prijmeni;rok_narozeni;pohlavi\nEva;Plavcova;2012;zena\n",
            content_type="text/csv",
        )
        preview_response = self.client.post(
            reverse("create_swimmer"),
            {
                "action": "preview_csv",
                "klub": self.club.pk,
                "csv_soubor": uploaded_file,
            },
        )
        preview = preview_response.context["csv_preview"]
        assignment = TreneriKlubu.objects.get(
            trener=self.trainer,
            klub=self.club,
        )
        assignment.je_aktivni = False
        assignment.save(update_fields=("je_aktivni",))

        response = self.client.post(
            reverse("create_swimmer"),
            {
                "action": "confirm_csv",
                "import_id": preview["id"],
            },
        )

        self.assertRedirects(response, reverse("profile"))
        self.assertFalse(User.objects.filter(username="eva.plavcova").exists())

    def test_csv_import_rejects_duplicate_usernames_but_keeps_valid_rows(self):
        User.objects.create_user(username="already-taken")
        uploaded_file = SimpleUploadedFile(
            "plavci.csv",
            (
                "jmeno;prijmeni;rok_narozeni;pohlavi;uzivatelske_jmeno\n"
                "Eva;Plavcová;2012;zena;already-taken\n"
                "Jan;Nový;2011;muz;\n"
            ).encode("utf-8"),
            content_type="text/csv",
        )

        response = self.client.post(
            reverse("create_swimmer"),
            {
                "action": "preview_csv",
                "klub": self.club.pk,
                "csv_soubor": uploaded_file,
            },
        )

        self.assertEqual(response.status_code, 200)
        preview = response.context["csv_preview"]
        self.assertEqual(preview["valid_count"], 1)
        self.assertEqual(preview["invalid_count"], 1)
        self.assertContains(response, "Uživatelské jméno už existuje.")
        self.assertNotContains(response, "already-taken</td>")

    def test_trainer_cannot_assign_swimmer_to_unassigned_club(self):
        other_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Jiný klub",
        )

        response = self.client.post(
            reverse("create_swimmer"),
            self.swimmer_form_data(klub=other_club.pk),
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="swimmer").exists())
        self.assertFalse(Plavec.objects.exists())

    def test_trainer_cannot_create_swimmer_in_inactive_or_ended_club(self):
        inactive_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Neaktivní klub",
        )
        TreneriKlubu.objects.create(
            klub=inactive_club,
            trener=self.trainer,
            priradil_uzivatel=self.admin,
            zacatek_pusobeni=date.today(),
        )

        ended_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Ukončený klub",
        )
        TreneriKlubu.objects.create(
            klub=ended_club,
            trener=self.trainer,
            priradil_uzivatel=self.admin,
            zacatek_pusobeni=date(2020, 1, 1),
            konec_pusobeni=date.today() - timedelta(days=1),
        )
        inactive_club.je_aktivni = False
        inactive_club.save(update_fields=("je_aktivni",))

        for username, club in (
            ("inactive-club-swimmer", inactive_club),
            ("ended-club-swimmer", ended_club),
        ):
            with self.subTest(club=club.nazev):
                response = self.client.post(
                    reverse("create_swimmer"),
                    self.swimmer_form_data(username=username, klub=club.pk),
                )

                self.assertEqual(response.status_code, 200)
                self.assertFalse(User.objects.filter(username=username).exists())
                self.assertFalse(Plavec.objects.exists())

    def test_invalid_temporary_password_is_shown_in_czech(self):
        response = self.client.post(
            reverse("create_swimmer"),
            self.swimmer_form_data(
                password1="12345678",
                password2="12345678",
            ),
        )

        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertIn("password2", form.errors)
        self.assertContains(response, "Dočasné heslo")
        for error in form.errors["password2"]:
            self.assertContains(response, str(error))
        self.assertNotContains(response, "Your password")
        self.assertFalse(User.objects.filter(username="swimmer").exists())

    def test_non_trainer_cannot_create_swimmer(self):
        swimmer_user = User.objects.create_user(username="existing-swimmer")
        self.client.force_login(swimmer_user)

        response = self.client.get(reverse("create_swimmer"))

        self.assertRedirects(response, reverse("profile"))
        self.assertFalse(User.objects.filter(username="swimmer").exists())

    def test_public_registration_is_disabled(self):
        response = self.client.post(
            reverse("register"),
            self.swimmer_form_data(),
        )

        self.assertRedirects(response, reverse("login"))
        self.assertFalse(User.objects.filter(username="swimmer").exists())

    def test_trainer_profile_displays_assigned_club(self):
        response = self.client.get(reverse("profile"))

        self.assertContains(response, "Plavecký klub")
        self.assertContains(response, "Působení jako trenér")
        self.assertContains(response, 'data-bs-target="#klub-modal-')
        self.assertContains(response, "Datum založení")
        self.assertContains(response, "Klubový popis")

    def test_home_redirects_trainer_to_dashboard(self):
        response = self.client.get(reverse("home"))

        self.assertRedirects(response, reverse("coach_dashboard"))

    def test_trainer_can_create_race_only_in_active_assigned_club(self):
        start = timezone.localtime(timezone.now() + timedelta(days=7))
        end = start + timedelta(hours=2)
        race_data = {
            "klub": self.club.pk,
            "nazev": "Jarní závody",
            "zacatek": start.strftime("%Y-%m-%dT%H:%M"),
            "konec": end.strftime("%Y-%m-%dT%H:%M"),
            "misto": "Praha",
            "delka_bazenu_m": 25,
            "popis": "Kontrolní závod",
        }

        response = self.client.post(
            reverse("create_race"),
            {**race_data, **self.race_discipline_form_data()},
        )

        self.assertRedirects(response, reverse("trainer_races"))
        race = Zavod.objects.get(nazev="Jarní závody")
        self.assertEqual(race.klub, self.club)
        self.assertEqual(race.vytvoril_trener, self.trainer)
        race_discipline = DisciplinyZavodu.objects.get(zavod=race)
        self.assertEqual(race_discipline.disciplina.nazev, "100 m volný způsob")
        self.assertEqual(race_discipline.poradi, 1)
        races_response = self.client.get(reverse("trainer_races"))
        self.assertContains(races_response, "100 m volný způsob")

        other_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Cizí klub",
        )
        response = self.client.post(
            reverse("create_race"),
            {
                **race_data,
                **self.race_discipline_form_data(),
                "klub": other_club.pk,
                "nazev": "Neoprávněný závod",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Zavod.objects.filter(nazev="Neoprávněný závod").exists())

    def test_trainer_can_add_multiple_disciplines_to_one_race(self):
        start = timezone.localtime(timezone.now() + timedelta(days=7))
        end = start + timedelta(hours=2)
        second_discipline, _ = Disciplina.objects.get_or_create(
            kod="volny-zpusob-200",
            defaults={
                "nazev": "200 m volný způsob",
                "styl": "volny_zpusob",
                "delka_m": 200,
                "typ": "individualni",
            },
        )
        age_category = VekovaKategorie.objects.get(kod="mladsi-juniori-15-16")
        form_data = self.race_discipline_form_data()
        form_data.update(
            {
                "discipliny-TOTAL_FORMS": 2,
                "discipliny-1-disciplina": second_discipline.pk,
                "discipliny-1-vekova_kategorie": age_category.pk,
                "discipliny-1-kategorie_pohlavi": "otevrena",
                "discipliny-1-poradi": 2,
                "discipliny-1-cislo_discipliny": "",
                "discipliny-1-planovany_zacatek": "",
            }
        )
        response = self.client.post(
            reverse("create_race"),
            {
                "klub": self.club.pk,
                "nazev": "Vícedisciplinový závod",
                "zacatek": start.strftime("%Y-%m-%dT%H:%M"),
                "konec": end.strftime("%Y-%m-%dT%H:%M"),
                "misto": "Praha",
                "delka_bazenu_m": 25,
                "popis": "",
                **form_data,
            },
        )

        self.assertRedirects(response, reverse("trainer_races"))
        race = Zavod.objects.get(nazev="Vícedisciplinový závod")
        self.assertEqual(race.discipliny.count(), 2)
        self.assertEqual(
            list(race.discipliny.order_by("poradi").values_list("poradi", flat=True)),
            [1, 2],
        )

    def test_trainer_can_edit_upcoming_race_and_reorder_disciplines(self):
        start = timezone.localtime(timezone.now() + timedelta(days=7))
        race = Zavod.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Původní název",
            zacatek=start,
            konec=start + timedelta(hours=2),
            misto="Praha",
            delka_bazenu_m=25,
            popis="Původní popis",
        )
        age_category = VekovaKategorie.objects.get(kod="mladsi-juniori-15-16")
        first_discipline = DisciplinyZavodu.objects.create(
            zavod=race,
            disciplina=Disciplina.objects.get(kod="volny-zpusob-100"),
            vekova_kategorie=age_category,
            kategorie_pohlavi="otevrena",
            poradi=1,
        )
        second_discipline, _ = Disciplina.objects.get_or_create(
            kod="volny-zpusob-200",
            defaults={
                "nazev": "200 m volný způsob",
                "styl": "volny_zpusob",
                "delka_m": 200,
                "typ": "individualni",
            },
        )
        second_race_discipline = DisciplinyZavodu.objects.create(
            zavod=race,
            disciplina=second_discipline,
            vekova_kategorie=age_category,
            kategorie_pohlavi="otevrena",
            poradi=2,
        )
        third_discipline, _ = Disciplina.objects.get_or_create(
            kod="volny-zpusob-400",
            defaults={
                "nazev": "400 m volný způsob",
                "styl": "volny_zpusob",
                "delka_m": 400,
                "typ": "individualni",
            },
        )
        data = self.race_edit_form_data(
            race,
            [first_discipline, second_race_discipline],
        )
        data.update(
            {
                "discipliny-TOTAL_FORMS": 3,
                "discipliny-2-disciplina": third_discipline.pk,
                "discipliny-2-vekova_kategorie": age_category.pk,
                "discipliny-2-kategorie_pohlavi": "otevrena",
                "discipliny-2-poradi": 3,
                "discipliny-2-cislo_discipliny": "",
                "discipliny-2-planovany_zacatek": "",
            }
        )
        data.update(
            {
                "nazev": "Upravený název",
                "misto": "Brno",
                "popis": "Upravený popis",
                "klub": Klub.objects.create(
                    mesto=self.club.mesto,
                    vytvoril_uzivatel=self.admin,
                    nazev="Klub pro kontrolu editace",
                ).pk,
                "discipliny-0-poradi": 2,
                "discipliny-1-poradi": 1,
            }
        )

        response = self.client.post(
            reverse("edit_race", args=(race.pk,)),
            data,
        )

        self.assertRedirects(
            response,
            reverse("trainer_race_detail", args=(race.pk,)),
        )
        race.refresh_from_db()
        first_discipline.refresh_from_db()
        second_race_discipline.refresh_from_db()
        self.assertEqual(race.nazev, "Upravený název")
        self.assertEqual(race.klub, self.club)
        self.assertEqual(race.misto, "Brno")
        self.assertEqual(race.popis, "Upravený popis")
        self.assertEqual(first_discipline.poradi, 2)
        self.assertEqual(second_race_discipline.poradi, 1)
        third_race_discipline = DisciplinyZavodu.objects.get(
            zavod=race,
            disciplina=third_discipline,
        )
        self.assertEqual(third_race_discipline.poradi, 3)
        self.assertEqual(race.discipliny.count(), 3)

        data = self.race_edit_form_data(
            race,
            [
                first_discipline,
                second_race_discipline,
                third_race_discipline,
            ],
        )
        data["discipliny-2-DELETE"] = "on"
        delete_response = self.client.post(
            reverse("edit_race", args=(race.pk,)),
            data,
        )

        self.assertRedirects(
            delete_response,
            reverse("trainer_race_detail", args=(race.pk,)),
        )
        self.assertFalse(
            DisciplinyZavodu.objects.filter(pk=third_race_discipline.pk).exists()
        )

    def test_race_edit_cannot_change_or_remove_discipline_with_registrations(self):
        start = timezone.localtime(timezone.now() + timedelta(days=7))
        race = Zavod.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Závod s přihláškou",
            zacatek=start,
            konec=start + timedelta(hours=2),
            misto="Praha",
            delka_bazenu_m=25,
        )
        discipline = DisciplinyZavodu.objects.create(
            zavod=race,
            disciplina=Disciplina.objects.get(kod="volny-zpusob-100"),
            vekova_kategorie=VekovaKategorie.objects.get(
                kod="mladsi-juniori-15-16"
            ),
            kategorie_pohlavi="zena",
            poradi=1,
        )
        swimmer_user = User.objects.create_user(username="locked-discipline-swimmer")
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2010,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )
        Registrace.objects.create(
            disciplina_zavodu=discipline,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
        )
        data = self.race_edit_form_data(race, [discipline])
        next_year_start = start.replace(year=start.year + 1)
        data.update(
            {
                "zacatek": next_year_start.strftime("%Y-%m-%dT%H:%M"),
                "konec": (next_year_start + timedelta(hours=2)).strftime(
                    "%Y-%m-%dT%H:%M"
                ),
            }
        )

        year_change_response = self.client.post(
            reverse("edit_race", args=(race.pk,)),
            data,
        )

        self.assertEqual(year_change_response.status_code, 200)
        self.assertContains(
            year_change_response,
            "Rok závodu nelze změnit, pokud už jsou v závodě přihlášení plavci.",
        )
        race.refresh_from_db()
        self.assertEqual(timezone.localtime(race.zacatek).year, start.year)

        data = self.race_edit_form_data(race, [discipline])
        planned_start = start + timedelta(minutes=20)
        data.update(
            {
                "discipliny-0-poradi": 3,
                "discipliny-0-planovany_zacatek": planned_start.strftime(
                    "%Y-%m-%dT%H:%M"
                ),
            }
        )

        schedule_response = self.client.post(
            reverse("edit_race", args=(race.pk,)),
            data,
        )

        self.assertRedirects(
            schedule_response,
            reverse("trainer_race_detail", args=(race.pk,)),
        )
        discipline.refresh_from_db()
        self.assertEqual(discipline.poradi, 3)
        self.assertEqual(
            timezone.localtime(discipline.planovany_zacatek).replace(second=0, microsecond=0),
            planned_start.replace(second=0, microsecond=0),
        )
        self.assertTrue(
            Registrace.objects.filter(disciplina_zavodu=discipline, plavec=swimmer).exists()
        )

        data = self.race_edit_form_data(race, [discipline])
        data["discipliny-0-vekova_kategorie"] = VekovaKategorie.objects.get(
            kod="dospeli-19-plus"
        ).pk

        changed_category_response = self.client.post(
            reverse("edit_race", args=(race.pk,)),
            data,
        )

        self.assertEqual(changed_category_response.status_code, 200)
        self.assertContains(
            changed_category_response,
            "Disciplínu ani její věkovou či pohlavní kategorii nelze měnit",
        )
        discipline.refresh_from_db()
        self.assertEqual(discipline.vekova_kategorie.kod, "mladsi-juniori-15-16")
        self.assertTrue(
            Registrace.objects.filter(disciplina_zavodu=discipline, plavec=swimmer).exists()
        )

        data = self.race_edit_form_data(race, [discipline])
        data["discipliny-0-DELETE"] = "on"
        delete_response = self.client.post(
            reverse("edit_race", args=(race.pk,)),
            data,
        )

        self.assertEqual(delete_response.status_code, 200)
        self.assertContains(
            delete_response,
            "Disciplínu s přihláškami nebo výsledky nelze odstranit.",
        )
        self.assertTrue(DisciplinyZavodu.objects.filter(pk=discipline.pk).exists())
        self.assertTrue(
            Registrace.objects.filter(disciplina_zavodu=discipline, plavec=swimmer).exists()
        )

    def test_race_edit_is_limited_to_upcoming_races_and_assigned_clubs(self):
        upcoming_start = timezone.now() + timedelta(days=2)
        upcoming_race = Zavod.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Nadcházející závod",
            zacatek=upcoming_start,
            konec=upcoming_start + timedelta(hours=2),
            misto="Praha",
            delka_bazenu_m=25,
        )
        past_start = timezone.now() - timedelta(days=2)
        started_race = Zavod.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Proběhlý závod",
            zacatek=past_start,
            konec=past_start + timedelta(hours=2),
            misto="Praha",
            delka_bazenu_m=25,
        )
        other_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Nezařazený klub editace",
        )
        foreign_race = Zavod.objects.create(
            klub=other_club,
            vytvoril_trener=self.trainer,
            nazev="Cizí závod editace",
            zacatek=upcoming_start,
            konec=upcoming_start + timedelta(hours=2),
            misto="Brno",
            delka_bazenu_m=50,
        )

        started_response = self.client.get(
            reverse("edit_race", args=(started_race.pk,))
        )
        started_post_response = self.client.post(
            reverse("edit_race", args=(started_race.pk,)),
            {"nazev": "Neoprávněná změna"},
        )
        foreign_response = self.client.get(
            reverse("edit_race", args=(foreign_race.pk,))
        )
        self.assertRedirects(
            started_response,
            reverse("trainer_race_detail", args=(started_race.pk,)),
        )
        self.assertRedirects(
            started_post_response,
            reverse("trainer_race_detail", args=(started_race.pk,)),
        )
        self.assertEqual(foreign_response.status_code, 404)
        started_race.refresh_from_db()
        self.assertEqual(started_race.nazev, "Proběhlý závod")
        self.assertContains(
            self.client.get(reverse("trainer_race_detail", args=(upcoming_race.pk,))),
            "Upravit závod",
        )
        self.assertNotContains(
            self.client.get(reverse("trainer_race_detail", args=(started_race.pk,))),
            "Upravit závod",
        )

        swimmer_user = User.objects.create_user(username="race-edit-swimmer")
        Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="muz",
            rok_narozeni=2011,
        )
        self.client.force_login(swimmer_user)
        swimmer_response = self.client.get(
            reverse("edit_race", args=(upcoming_race.pk,))
        )
        self.assertRedirects(swimmer_response, reverse("profile"))

    def test_trainer_can_register_active_club_swimmer_after_creating_race(self):
        start = timezone.localtime(timezone.now() + timedelta(days=7))
        swimmer_user = User.objects.create_user(
            username="race-entry-swimmer",
            first_name="Eva",
            last_name="Plavcová",
        )
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=start.year - 16,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )
        race = Zavod.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Závod pro přihlášení",
            zacatek=start,
            konec=start + timedelta(hours=2),
            misto="Praha",
            delka_bazenu_m=25,
        )
        discipline = DisciplinyZavodu.objects.create(
            zavod=race,
            disciplina=Disciplina.objects.get(kod="volny-zpusob-100"),
            vekova_kategorie=VekovaKategorie.objects.get(
                kod="mladsi-juniori-15-16"
            ),
            kategorie_pohlavi="zena",
            poradi=1,
        )

        invalid_response = self.client.post(
            reverse("trainer_race_detail", args=(race.pk,)),
            {
                "action": "save_registrations",
                "disciplina_zavodu_id": discipline.pk,
                "plavci": [swimmer.pk],
                f"rozplavba_{swimmer.pk}": "0",
                f"prihlaseny_cas_{swimmer.pk}": "neplatny-cas",
            },
        )
        self.assertRedirects(
            invalid_response,
            reverse("trainer_race_detail", args=(race.pk,)),
        )
        self.assertFalse(Registrace.objects.filter(disciplina_zavodu=discipline).exists())

        response = self.client.post(
            reverse("trainer_race_detail", args=(race.pk,)),
            {
                "action": "save_registrations",
                "disciplina_zavodu_id": discipline.pk,
                "plavci": [swimmer.pk],
                f"rozplavba_{swimmer.pk}": "2",
                f"prihlaseny_cas_{swimmer.pk}": "1:05.67",
            },
        )

        self.assertRedirects(
            response,
            reverse("trainer_race_detail", args=(race.pk,)),
        )
        registration = Registrace.objects.get(
            disciplina_zavodu=discipline,
            plavec=swimmer,
        )
        self.assertEqual(registration.stav, StavRegistrace.PRIHLASEN)
        self.assertEqual(registration.vytvoril_trener, self.trainer)
        self.assertEqual(registration.cislo_rozplavby, 2)
        self.assertEqual(registration.prihlaseny_cas_setiny, 6567)
        self.assertEqual(registration.prihlaseny_cas_formatovany, "1:05.67")
        detail_response = self.client.get(
            reverse("trainer_race_detail", args=(race.pk,))
        )
        self.assertContains(detail_response, "Eva")
        self.assertContains(detail_response, "16 let")
        self.assertContains(detail_response, "value=\"1:05.67\"")

    def test_trainer_cannot_register_swimmer_outside_club_or_category(self):
        outside_user = User.objects.create_user(username="outside-race-swimmer")
        outside_swimmer = Plavec.objects.create(
            uzivatel=outside_user,
            pohlavi="muz",
            rok_narozeni=2011,
        )
        other_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Externí klub závodu",
        )
        ClenstviKlubu.objects.create(
            klub=other_club,
            plavec=outside_swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )
        start = timezone.localtime(timezone.now() + timedelta(days=7))
        race = Zavod.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Soukromý závod",
            zacatek=start,
            konec=start + timedelta(hours=2),
            misto="Praha",
            delka_bazenu_m=25,
        )
        discipline = DisciplinyZavodu.objects.create(
            zavod=race,
            disciplina=Disciplina.objects.get(kod="volny-zpusob-100"),
            vekova_kategorie=VekovaKategorie.objects.get(
                kod="mladsi-juniori-15-16"
            ),
            kategorie_pohlavi="zena",
            poradi=1,
        )

        outside_response = self.client.post(
            reverse("trainer_race_detail", args=(race.pk,)),
            {
                "action": "save_registrations",
                "disciplina_zavodu_id": discipline.pk,
                "plavci": [outside_swimmer.pk],
            },
        )
        self.assertRedirects(
            outside_response,
            reverse("trainer_race_detail", args=(race.pk,)),
        )
        self.assertFalse(Registrace.objects.filter(disciplina_zavodu=discipline).exists())

        local_user = User.objects.create_user(username="wrong-gender-race-swimmer")
        local_swimmer = Plavec.objects.create(
            uzivatel=local_user,
            pohlavi="muz",
            rok_narozeni=2011,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=local_swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )
        category_response = self.client.post(
            reverse("trainer_race_detail", args=(race.pk,)),
            {
                "action": "save_registrations",
                "disciplina_zavodu_id": discipline.pk,
                "plavci": [local_swimmer.pk],
            },
        )
        self.assertRedirects(
            category_response,
            reverse("trainer_race_detail", args=(race.pk,)),
        )
        self.assertFalse(Registrace.objects.filter(disciplina_zavodu=discipline).exists())
        detail_response = self.client.get(
            reverse("trainer_race_detail", args=(race.pk,))
        )
        self.assertNotContains(detail_response, "wrong-gender-race-swimmer")

    def test_trainer_cannot_view_or_modify_race_or_training_from_unassigned_club(self):
        other_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Nezařazený klub detailu",
        )
        race_start = timezone.now() + timedelta(days=7)
        race = Zavod.objects.create(
            klub=other_club,
            vytvoril_trener=self.trainer,
            nazev="Cizí soukromý závod",
            zacatek=race_start,
            konec=race_start + timedelta(hours=2),
            misto="Brno",
            delka_bazenu_m=50,
        )
        discipline = DisciplinyZavodu.objects.create(
            zavod=race,
            disciplina=Disciplina.objects.get(kod="volny-zpusob-100"),
            vekova_kategorie=VekovaKategorie.objects.get(kod="dospeli-19-plus"),
            kategorie_pohlavi="otevrena",
            poradi=1,
        )
        training_start = timezone.now() - timedelta(days=1)
        training = Trenink.objects.create(
            klub=other_club,
            vytvoril_trener=self.trainer,
            nazev="Cizí soukromý trénink",
            zacatek=training_start,
            konec=training_start + timedelta(hours=1),
            plan="Soukromý plán",
        )

        race_url = reverse("trainer_race_detail", args=(race.pk,))
        training_url = reverse("trainer_training_detail", args=(training.pk,))
        for url in (race_url, training_url):
            with self.subTest(method="GET", url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

        race_response = self.client.post(
            race_url,
            {
                "action": "save_registrations",
                "disciplina_zavodu_id": discipline.pk,
                "plavci": [],
            },
        )
        training_response = self.client.post(
            training_url,
            {
                "action": "save_report",
                "skutecny_prubeh": "Neoprávněná změna",
            },
        )

        self.assertEqual(race_response.status_code, 404)
        self.assertEqual(training_response.status_code, 404)
        self.assertFalse(Registrace.objects.filter(disciplina_zavodu=discipline).exists())
        self.assertEqual(training.skutecny_prubeh, "")
        self.assertFalse(Dochazka.objects.filter(trenink=training).exists())

    def test_trainer_enters_completed_race_results_and_swimmer_sees_them(self):
        swimmer_user = User.objects.create_user(
            username="result-swimmer",
            first_name="Eva",
            last_name="Plavcová",
        )
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2010,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today() - timedelta(days=10),
        )
        start = timezone.now() - timedelta(days=2)
        race = Zavod.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Dokončený závod s výsledkem",
            zacatek=start,
            konec=start + timedelta(hours=2),
            misto="Praha",
            delka_bazenu_m=25,
        )
        discipline = DisciplinyZavodu.objects.create(
            zavod=race,
            disciplina=Disciplina.objects.get(kod="volny-zpusob-100"),
            vekova_kategorie=VekovaKategorie.objects.get(kod="bez-vekoveho-omezeni"),
            kategorie_pohlavi="otevrena",
            poradi=1,
        )
        registration = Registrace.objects.create(
            disciplina_zavodu=discipline,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavRegistrace.PRIHLASEN,
            cislo_rozplavby=2,
            prihlaseny_cas_setiny=6567,
        )

        response = self.client.post(
            reverse("trainer_race_detail", args=(race.pk,)),
            {
                "action": "save_results",
                "disciplina_zavodu_id": discipline.pk,
                f"vysledky-{discipline.pk}-TOTAL_FORMS": 1,
                f"vysledky-{discipline.pk}-INITIAL_FORMS": 1,
                f"vysledky-{discipline.pk}-MIN_NUM_FORMS": 0,
                f"vysledky-{discipline.pk}-MAX_NUM_FORMS": 500,
                f"vysledky-{discipline.pk}-0-registrace_id": registration.pk,
                f"vysledky-{discipline.pk}-0-stav": StavVysledku.PLATNY,
                f"vysledky-{discipline.pk}-0-cas": "1:04.37",
                f"vysledky-{discipline.pk}-0-umisteni": 1,
                f"vysledky-{discipline.pk}-0-body": "500.00",
                f"vysledky-{discipline.pk}-0-poznamka": "",
            },
        )

        self.assertRedirects(
            response,
            reverse("trainer_race_detail", args=(race.pk,)),
        )
        result = Vysledek.objects.get(registrace=registration)
        self.assertEqual(result.cas_setiny, 6437)
        self.assertEqual(result.cas_formatovany, "1:04.37")
        self.assertEqual(result.umisteni, 1)
        self.assertEqual(result.zadal_trener, self.trainer)
        self.assertTrue(result.je_zverejneny)
        self.assertEqual(
            result.cast_zavodu.typ,
            TypCastiZavodu.FINALE,
        )
        trainer_result_response = self.client.get(
            reverse("trainer_race_detail", args=(race.pk,))
        )
        self.assertContains(trainer_result_response, "Přihlášený čas")
        self.assertContains(trainer_result_response, "Výsledný čas")
        self.assertContains(trainer_result_response, "1:05.67")
        self.assertContains(trainer_result_response, "value=\"1:04.37\"")
        self.assertContains(trainer_result_response, ">2</td>")

        self.client.force_login(swimmer_user)
        dashboard_response = self.client.get(reverse("swimmer_dashboard"))
        self.assertContains(dashboard_response, "Dokončený závod s výsledkem")
        self.assertContains(dashboard_response, "1:04.37")
        self.assertContains(dashboard_response, "1. místo")

    def test_trainer_cannot_enter_race_results_before_race_ends(self):
        start = timezone.now() + timedelta(days=2)
        race = Zavod.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Budoucí závod",
            zacatek=start,
            konec=start + timedelta(hours=2),
            misto="Praha",
            delka_bazenu_m=25,
        )

        response = self.client.post(
            reverse("trainer_race_detail", args=(race.pk,)),
            {
                "action": "save_results",
                "disciplina_zavodu_id": 1,
            },
        )

        self.assertRedirects(
            response,
            reverse("trainer_race_detail", args=(race.pk,)),
        )
        self.assertFalse(Vysledek.objects.exists())

    def test_trainer_can_create_training_only_in_active_assigned_club(self):
        start = timezone.localtime(timezone.now() + timedelta(days=2))
        end = start + timedelta(hours=1, minutes=30)
        training_data = {
            "klub": self.club.pk,
            "nazev": "Rychlostní trénink",
            "zacatek": start.strftime("%Y-%m-%dT%H:%M"),
            "konec": end.strftime("%Y-%m-%dT%H:%M"),
            "misto": "Městský bazén",
            "popis": "Technika a rychlost",
            "plan": "400 m rozplavání\\n8 × 100 m kraul",
        }

        response = self.client.post(reverse("create_training"), training_data)

        self.assertRedirects(response, reverse("trainer_trainings"))
        training = Trenink.objects.get(nazev="Rychlostní trénink")
        self.assertEqual(training.klub, self.club)
        self.assertEqual(training.vytvoril_trener, self.trainer)
        self.assertEqual(training.plan, "400 m rozplavání\\n8 × 100 m kraul")

        other_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Cizí klub",
        )
        response = self.client.post(
            reverse("create_training"),
            {
                **training_data,
                "klub": other_club.pk,
                "nazev": "Neoprávněný trénink",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            Trenink.objects.filter(nazev="Neoprávněný trénink").exists()
        )

    def test_trainer_schedules_show_only_active_assigned_clubs(self):
        future_start = timezone.now() + timedelta(days=3)
        other_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Cizí klub",
        )
        Zavod.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Náš závod",
            zacatek=future_start,
            konec=future_start + timedelta(hours=2),
            misto="Praha",
            delka_bazenu_m=25,
        )
        Zavod.objects.create(
            klub=other_club,
            vytvoril_trener=self.trainer,
            nazev="Cizí závod",
            zacatek=future_start,
            konec=future_start + timedelta(hours=2),
            misto="Brno",
            delka_bazenu_m=50,
        )
        Trenink.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Náš trénink",
            zacatek=future_start,
            konec=future_start + timedelta(hours=1),
            plan="Plán pro náš klub",
        )
        Trenink.objects.create(
            klub=other_club,
            vytvoril_trener=self.trainer,
            nazev="Cizí trénink",
            zacatek=future_start,
            konec=future_start + timedelta(hours=1),
            plan="Tajný plán",
        )

        race_response = self.client.get(reverse("trainer_races"))
        training_response = self.client.get(reverse("trainer_trainings"))
        dashboard_response = self.client.get(reverse("coach_dashboard"))

        self.assertContains(race_response, "Náš závod")
        self.assertNotContains(race_response, "Cizí závod")
        self.assertContains(training_response, "Náš trénink")
        self.assertContains(training_response, "Plán pro náš klub")
        self.assertNotContains(training_response, "Cizí trénink")
        self.assertNotContains(training_response, "Tajný plán")
        self.assertContains(dashboard_response, "Náš závod")
        self.assertContains(dashboard_response, "Náš trénink")
        self.assertNotContains(dashboard_response, "Cizí závod")
        self.assertNotContains(dashboard_response, "Cizí trénink")

    def test_trainer_cannot_schedule_for_inactive_or_ended_club(self):
        inactive_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Neaktivní klub",
            je_aktivni=False,
        )
        TreneriKlubu.objects.create(
            klub=inactive_club,
            trener=self.trainer,
            priradil_uzivatel=self.admin,
            zacatek_pusobeni=date.today(),
        )
        ended_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Ukončený klub",
        )
        TreneriKlubu.objects.create(
            klub=ended_club,
            trener=self.trainer,
            priradil_uzivatel=self.admin,
            zacatek_pusobeni=date(2020, 1, 1),
            konec_pusobeni=date.today() - timedelta(days=1),
        )
        future_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Budoucí klub",
        )
        TreneriKlubu.objects.create(
            klub=future_club,
            trener=self.trainer,
            priradil_uzivatel=self.admin,
            zacatek_pusobeni=date.today() + timedelta(days=1),
        )
        start = timezone.localtime(timezone.now() + timedelta(days=2))
        end = start + timedelta(hours=2)

        for club in (inactive_club, ended_club, future_club):
            with self.subTest(club=club.nazev):
                response = self.client.post(
                    reverse("create_race"),
                    {
                        **self.race_discipline_form_data(),
                        "klub": club.pk,
                        "nazev": "Nepovolený závod",
                        "zacatek": start.strftime("%Y-%m-%dT%H:%M"),
                        "konec": end.strftime("%Y-%m-%dT%H:%M"),
                        "misto": "Praha",
                        "delka_bazenu_m": 25,
                        "popis": "",
                    },
                )

                self.assertEqual(response.status_code, 200)
                self.assertFalse(
                    Zavod.objects.filter(klub=club).exists()
                )

    def test_trainer_cannot_schedule_race_ending_before_it_starts(self):
        start = timezone.localtime(timezone.now() + timedelta(days=4))
        end = start - timedelta(hours=1)

        response = self.client.post(
            reverse("create_race"),
            {
                "klub": self.club.pk,
                "nazev": "Neplatný interval",
                "zacatek": start.strftime("%Y-%m-%dT%H:%M"),
                "konec": end.strftime("%Y-%m-%dT%H:%M"),
                "misto": "Praha",
                "delka_bazenu_m": 25,
                "popis": "",
                **self.race_discipline_form_data(),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Konec musí následovat po začátku.")
        self.assertFalse(Zavod.objects.filter(nazev="Neplatný interval").exists())

    def test_swimmer_cannot_access_trainer_schedule_management(self):
        swimmer_user = User.objects.create_user(username="schedule-visitor")
        Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        self.client.force_login(swimmer_user)

        for route_name in (
            "trainer_races",
            "create_race",
            "trainer_trainings",
            "create_training",
        ):
            with self.subTest(route_name=route_name):
                response = self.client.get(reverse(route_name))

                self.assertRedirects(response, reverse("profile"))

    def test_swimmer_home_redirects_to_dashboard(self):
        swimmer_user = User.objects.create_user(username="dashboard-swimmer")
        Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        self.client.force_login(swimmer_user)

        response = self.client.get(reverse("home"))

        self.assertRedirects(response, reverse("swimmer_dashboard"))

    def test_swimmer_dashboard_only_shows_schedules_from_active_memberships(self):
        swimmer_user = User.objects.create_user(username="schedule-swimmer")
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today() - timedelta(days=5),
        )
        other_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Cizí klub",
        )
        future_membership_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Budoucí členství",
        )
        ClenstviKlubu.objects.create(
            klub=future_membership_club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today() + timedelta(days=1),
        )
        future_start = timezone.now() + timedelta(days=5)
        for club, suffix in (
            (self.club, "Moje"),
            (other_club, "Cizí"),
            (future_membership_club, "Budoucí"),
        ):
            Zavod.objects.create(
                klub=club,
                vytvoril_trener=self.trainer,
                nazev=f"{suffix} závod",
                zacatek=future_start,
                konec=future_start + timedelta(hours=2),
                misto="Praha",
                delka_bazenu_m=25,
            )
            Trenink.objects.create(
                klub=club,
                vytvoril_trener=self.trainer,
                nazev=f"{suffix} trénink",
                zacatek=future_start,
                konec=future_start + timedelta(hours=1),
                plan=f"{suffix} plán",
            )
        self.client.force_login(swimmer_user)

        response = self.client.get(reverse("swimmer_dashboard"))

        self.assertContains(response, "Moje závod")
        self.assertContains(response, "Moje trénink")
        self.assertContains(response, "Moje plán")
        self.assertNotContains(response, "Cizí závod")
        self.assertNotContains(response, "Cizí trénink")
        self.assertNotContains(response, "Cizí plán")
        self.assertNotContains(response, "Budoucí závod")
        self.assertNotContains(response, "Budoucí trénink")

    def test_swimmer_can_browse_all_races_and_trainings_without_trainer_actions(self):
        swimmer_user = User.objects.create_user(username="all-events-swimmer")
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today() - timedelta(days=5),
        )
        other_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Klub mimo členství",
        )
        future_start = timezone.now() + timedelta(days=5)
        past_start = timezone.now() - timedelta(days=5)
        for club, suffix in (
            (self.club, "Moje"),
            (other_club, "Cizí"),
        ):
            for label, start in (("nadcházející", future_start), ("proběhlý", past_start)):
                Zavod.objects.create(
                    klub=club,
                    vytvoril_trener=self.trainer,
                    nazev=f"{suffix} {label} závod",
                    zacatek=start,
                    konec=start + timedelta(hours=2),
                    misto="Praha",
                    delka_bazenu_m=25,
                )
                Trenink.objects.create(
                    klub=club,
                    vytvoril_trener=self.trainer,
                    nazev=f"{suffix} {label} trénink",
                    zacatek=start,
                    konec=start + timedelta(hours=1),
                    plan="Plán",
                )
        self.client.force_login(swimmer_user)

        dashboard_response = self.client.get(reverse("swimmer_dashboard"))
        races_response = self.client.get(reverse("swimmer_races"))
        trainings_response = self.client.get(reverse("swimmer_trainings"))

        self.assertContains(dashboard_response, reverse("swimmer_races"))
        self.assertContains(dashboard_response, reverse("swimmer_trainings"))
        self.assertContains(races_response, "Moje nadcházející závod")
        self.assertContains(races_response, "Moje proběhlý závod")
        self.assertNotContains(races_response, "Cizí")
        self.assertNotContains(races_response, "Naplánovat závod")
        self.assertNotContains(races_response, "<form")
        self.assertContains(trainings_response, "Moje nadcházející trénink")
        self.assertContains(trainings_response, "Moje proběhlý trénink")
        self.assertNotContains(trainings_response, "Cizí")
        self.assertNotContains(trainings_response, "Naplánovat trénink")
        self.assertNotContains(trainings_response, "<form")

    def test_swimmer_race_detail_shows_all_published_results(self):
        swimmer_user = User.objects.create_user(
            username="result-detail-swimmer",
            first_name="Eva",
            last_name="Plavcová",
        )
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today() - timedelta(days=5),
        )
        teammate_user = User.objects.create_user(username="result-detail-teammate")
        teammate = Plavec.objects.create(
            uzivatel=teammate_user,
            pohlavi="zena",
            rok_narozeni=2011,
        )
        race_start = timezone.now() - timedelta(days=3)
        race = Zavod.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Závod se zveřejněným výsledkem",
            zacatek=race_start,
            konec=race_start + timedelta(hours=2),
            misto="Praha",
            delka_bazenu_m=25,
        )
        discipline = DisciplinyZavodu.objects.create(
            zavod=race,
            disciplina=Disciplina.objects.get(kod="volny-zpusob-100"),
            vekova_kategorie=VekovaKategorie.objects.get(kod="dospeli-19-plus"),
            kategorie_pohlavi="zena",
            poradi=1,
        )
        registration = Registrace.objects.create(
            disciplina_zavodu=discipline,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
        )
        final = CastZavodu.objects.create(
            disciplina_zavodu=discipline,
            typ=TypCastiZavodu.FINALE,
            cislo=1,
        )
        Vysledek.objects.create(
            registrace=registration,
            cast_zavodu=final,
            cas_setiny=6437,
            umisteni=1,
            zadal_trener=self.trainer,
            je_zverejneny=True,
        )
        unpublished_part = CastZavodu.objects.create(
            disciplina_zavodu=discipline,
            typ=TypCastiZavodu.ROZPLAVBA,
            cislo=1,
        )
        Vysledek.objects.create(
            registrace=registration,
            cast_zavodu=unpublished_part,
            cas_setiny=7000,
            zadal_trener=self.trainer,
            je_zverejneny=False,
        )
        teammate_registration = Registrace.objects.create(
            disciplina_zavodu=discipline,
            plavec=teammate,
            vytvoril_trener=self.trainer,
        )
        Vysledek.objects.create(
            registrace=teammate_registration,
            cast_zavodu=final,
            cas_setiny=6000,
            umisteni=2,
            zadal_trener=self.trainer,
            je_zverejneny=True,
        )
        self.client.force_login(swimmer_user)

        response = self.client.get(
            reverse("swimmer_race_detail", args=(race.pk,))
        )

        self.assertContains(response, "Zveřejněné výsledky")
        self.assertContains(response, "1:04.37")
        self.assertContains(response, "1.")
        self.assertContains(response, "result-detail-teammate")
        self.assertContains(response, "1:00.00")
        self.assertNotContains(response, "1:10.00")

    def test_swimmer_can_open_race_and_training_details_for_active_club(self):
        swimmer_user = User.objects.create_user(
            username="detail-swimmer",
            first_name="Eva",
            last_name="Plavcová",
        )
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )
        teammate_user = User.objects.create_user(
            username="detail-teammate",
            first_name="Anna",
            last_name="Spoluplavkyně",
        )
        teammate = Plavec.objects.create(
            uzivatel=teammate_user,
            pohlavi="zena",
            rok_narozeni=2011,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=teammate,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )
        start = timezone.now() + timedelta(days=5)
        race = Zavod.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Detailní klubový závod",
            zacatek=start,
            konec=start + timedelta(hours=2),
            misto="Praha",
            delka_bazenu_m=25,
        )
        age_category = VekovaKategorie.objects.get(kod="dospeli-19-plus")
        first_event = DisciplinyZavodu.objects.create(
            zavod=race,
            disciplina=Disciplina.objects.get(kod="volny-zpusob-100"),
            vekova_kategorie=age_category,
            kategorie_pohlavi="zena",
            poradi=1,
        )
        second_event = DisciplinyZavodu.objects.create(
            zavod=race,
            disciplina=Disciplina.objects.get(kod="volny-zpusob-200"),
            vekova_kategorie=age_category,
            kategorie_pohlavi="zena",
            poradi=2,
        )
        Registrace.objects.create(
            disciplina_zavodu=first_event,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
        )
        Registrace.objects.create(
            disciplina_zavodu=first_event,
            plavec=teammate,
            vytvoril_trener=self.trainer,
        )
        Registrace.objects.create(
            disciplina_zavodu=second_event,
            plavec=teammate,
            vytvoril_trener=self.trainer,
        )
        training = Trenink.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Detailní klubový trénink",
            zacatek=start,
            konec=start + timedelta(hours=1),
            misto="Městský bazén",
            plan="Plán pro detail",
        )
        OdpovedUcastiTreninku.objects.create(
            trenink=training,
            plavec=swimmer,
            odpoved=OdpovedNaTrenink.PRIJDU,
        )
        OdpovedUcastiTreninku.objects.create(
            trenink=training,
            plavec=teammate,
            odpoved=OdpovedNaTrenink.PRIJDU,
        )
        absent_user = User.objects.create_user(
            username="detail-absent",
            first_name="Petr",
            last_name="Nepřijde",
        )
        absent_swimmer = Plavec.objects.create(
            uzivatel=absent_user,
            pohlavi="muz",
            rok_narozeni=2011,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=absent_swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )
        OdpovedUcastiTreninku.objects.create(
            trenink=training,
            plavec=absent_swimmer,
            odpoved=OdpovedNaTrenink.NEPRIJDU,
        )
        self.client.force_login(swimmer_user)

        dashboard_response = self.client.get(reverse("swimmer_dashboard"))
        race_url = reverse("swimmer_race_detail", args=(race.pk,))
        training_url = reverse("swimmer_training_detail", args=(training.pk,))
        self.assertContains(dashboard_response, race_url)
        self.assertContains(dashboard_response, training_url)

        race_response = self.client.get(race_url)
        self.assertContains(race_response, "100 m volný způsob")
        self.assertContains(race_response, "200 m volný způsob")
        self.assertContains(race_response, "Eva Plavcová")
        self.assertContains(race_response, "Anna Spoluplavkyně")
        self.assertContains(race_response, "1. 100 m volný způsob")
        self.assertContains(race_response, "2. 200 m volný způsob")

        training_response = self.client.get(training_url)
        self.assertContains(training_response, "Jan Trenér")
        self.assertContains(training_response, "Eva Plavcová")
        self.assertContains(training_response, "Anna Spoluplavkyně")
        self.assertContains(training_response, "Plán pro detail")
        self.assertNotContains(training_response, "Petr Nepřijde")

    def test_swimmer_training_detail_shows_actual_attendance_after_training(self):
        swimmer_user = User.objects.create_user(
            username="completed-detail-swimmer",
            first_name="Eva",
            last_name="Plavcová",
        )
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today() - timedelta(days=5),
        )
        absent_user = User.objects.create_user(
            username="completed-detail-absent",
            first_name="Petr",
            last_name="Nepřítomný",
        )
        absent_swimmer = Plavec.objects.create(
            uzivatel=absent_user,
            pohlavi="muz",
            rok_narozeni=2011,
        )
        start = timezone.now() - timedelta(days=2)
        training = Trenink.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Detail proběhlého tréninku",
            zacatek=start,
            konec=start + timedelta(hours=1),
            skutecny_prubeh="Odplavaný trénink",
        )
        Dochazka.objects.create(
            trenink=training,
            plavec=swimmer,
            stav="pritomen",
            oznacil_trener=self.trainer,
        )
        Dochazka.objects.create(
            trenink=training,
            plavec=absent_swimmer,
            stav="nepritomen",
            oznacil_trener=self.trainer,
        )
        self.client.force_login(swimmer_user)

        response = self.client.get(
            reverse("swimmer_training_detail", args=(training.pk,))
        )

        self.assertContains(response, "Skutečný průběh")
        self.assertContains(response, "Odplavaný trénink")
        self.assertContains(response, "Skutečně přítomní")
        self.assertContains(response, "Eva Plavcová")
        self.assertContains(response, "Moje docházka:")
        self.assertNotContains(response, "Petr Nepřítomný")

    def test_swimmer_cannot_open_event_details_from_unrelated_club(self):
        swimmer_user = User.objects.create_user(username="unrelated-detail-swimmer")
        Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        start = timezone.now() + timedelta(days=3)
        race = Zavod.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Cizí závod pro detail",
            zacatek=start,
            konec=start + timedelta(hours=2),
            misto="Praha",
            delka_bazenu_m=25,
        )
        training = Trenink.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Cizí trénink pro detail",
            zacatek=start,
            konec=start + timedelta(hours=1),
        )
        self.client.force_login(swimmer_user)

        for route_name, object_id in (
            ("swimmer_race_detail", race.pk),
            ("swimmer_training_detail", training.pk),
        ):
            with self.subTest(route_name=route_name):
                response = self.client.get(reverse(route_name, args=(object_id,)))

                self.assertEqual(response.status_code, 404)

    def test_swimmer_with_future_or_ended_membership_cannot_access_club_events(self):
        today = timezone.localdate()
        memberships = (
            ("future-membership-swimmer", today + timedelta(days=1), None),
            (
                "ended-membership-swimmer",
                today - timedelta(days=30),
                today - timedelta(days=1),
            ),
        )
        start = timezone.now() + timedelta(days=3)
        race = Zavod.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Závod bez aktuálního členství",
            zacatek=start,
            konec=start + timedelta(hours=2),
            misto="Praha",
            delka_bazenu_m=25,
        )
        training = Trenink.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Trénink bez aktuálního členství",
            zacatek=start,
            konec=start + timedelta(hours=1),
        )
        event_urls = (
            reverse("swimmer_race_detail", args=(race.pk,)),
            reverse("swimmer_training_detail", args=(training.pk,)),
        )

        for username, membership_start, membership_end in memberships:
            with self.subTest(username=username):
                swimmer_user = User.objects.create_user(username=username)
                swimmer = Plavec.objects.create(
                    uzivatel=swimmer_user,
                    pohlavi="zena",
                    rok_narozeni=2012,
                )
                ClenstviKlubu.objects.create(
                    klub=self.club,
                    plavec=swimmer,
                    vytvoril_trener=self.trainer,
                    stav=StavClenstvi.AKTIVNI,
                    zacatek_clenstvi=membership_start,
                    konec_clenstvi=membership_end,
                )
                self.client.force_login(swimmer_user)

                for url in event_urls:
                    self.assertEqual(self.client.get(url).status_code, 404)
                response = self.client.post(
                    reverse("respond_to_training", args=(training.pk,)),
                    {"odpoved": OdpovedNaTrenink.PRIJDU},
                )

                self.assertEqual(response.status_code, 404)
                self.assertFalse(
                    OdpovedUcastiTreninku.objects.filter(
                        trenink=training,
                        plavec=swimmer,
                    ).exists()
                )

    def test_swimmer_can_update_training_response_and_trainer_sees_groups(self):
        swimmer_user = User.objects.create_user(
            username="rsvp-swimmer",
            first_name="Eva",
            last_name="Plavcová",
        )
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )
        start = timezone.now() + timedelta(days=3)
        training = Trenink.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Trénink s odpověďmi",
            zacatek=start,
            konec=start + timedelta(hours=1),
            plan="Plán pro plavce",
        )
        self.client.force_login(swimmer_user)

        dashboard_response = self.client.get(reverse("swimmer_dashboard"))
        self.assertContains(dashboard_response, "Přijdu")
        self.assertContains(dashboard_response, "Nepřijdu")
        self.assertContains(dashboard_response, "Zatím jste neodpověděl/a.")

        response = self.client.post(
            reverse("respond_to_training", args=(training.pk,)),
            {"odpoved": OdpovedNaTrenink.PRIJDU},
        )
        self.assertRedirects(response, reverse("swimmer_dashboard"))
        self.assertEqual(
            OdpovedUcastiTreninku.objects.get(trenink=training, plavec=swimmer).odpoved,
            OdpovedNaTrenink.PRIJDU,
        )

        self.client.post(
            reverse("respond_to_training", args=(training.pk,)),
            {"odpoved": OdpovedNaTrenink.NEPRIJDU},
        )
        self.assertEqual(
            OdpovedUcastiTreninku.objects.filter(
                trenink=training,
                plavec=swimmer,
            ).count(),
            1,
        )
        self.assertEqual(
            OdpovedUcastiTreninku.objects.get(trenink=training, plavec=swimmer).odpoved,
            OdpovedNaTrenink.NEPRIJDU,
        )

        self.client.force_login(self.trainer_user)
        detail_response = self.client.get(
            reverse("trainer_training_detail", args=(training.pk,))
        )
        self.assertContains(detail_response, "Nepřijdou (1)")
        self.assertContains(detail_response, "Eva Plavcová")
        self.assertContains(detail_response, "Bez odpovědi (0)")
        self.assertNotContains(detail_response, "Přijdou (1)")

    def test_swimmer_cannot_respond_for_unrelated_club_training(self):
        swimmer_user = User.objects.create_user(username="isolated-rsvp-swimmer")
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="muz",
            rok_narozeni=2011,
        )
        other_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Odpovědi cizí klub",
        )
        start = timezone.now() + timedelta(days=3)
        training = Trenink.objects.create(
            klub=other_club,
            vytvoril_trener=self.trainer,
            nazev="Cizí trénink",
            zacatek=start,
            konec=start + timedelta(hours=1),
        )
        self.client.force_login(swimmer_user)

        response = self.client.post(
            reverse("respond_to_training", args=(training.pk,)),
            {"odpoved": OdpovedNaTrenink.PRIJDU},
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(
            OdpovedUcastiTreninku.objects.filter(trenink=training).exists()
        )

    def test_swimmer_cannot_open_trainer_race_or_training_details(self):
        swimmer_user = User.objects.create_user(username="detail-visitor")
        Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        start = timezone.now() + timedelta(days=3)
        race = Zavod.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Závod pouze pro trenéra",
            zacatek=start,
            konec=start + timedelta(hours=2),
            misto="Praha",
            delka_bazenu_m=25,
        )
        training = Trenink.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Trénink pouze pro trenéra",
            zacatek=start,
            konec=start + timedelta(hours=1),
            plan="Interní plán trenéra",
        )
        self.client.force_login(swimmer_user)

        for route_name, object_id in (
            ("trainer_race_detail", race.pk),
            ("trainer_training_detail", training.pk),
        ):
            with self.subTest(route_name=route_name):
                response = self.client.get(reverse(route_name, args=(object_id,)))

                self.assertRedirects(response, reverse("profile"))

    def test_trainer_records_actual_training_report_and_attendance_after_session(self):
        swimmer_user = User.objects.create_user(
            username="attendance-swimmer",
            first_name="Petr",
            last_name="Plavec",
        )
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="muz",
            rok_narozeni=2011,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today() - timedelta(days=5),
        )
        start = timezone.now() - timedelta(days=2)
        training = Trenink.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Proběhlý trénink",
            zacatek=start,
            konec=start + timedelta(hours=1),
            plan="Původní plán",
        )

        report_response = self.client.post(
            reverse("trainer_training_detail", args=(training.pk,)),
            {
                "action": "save_report",
                "skutecny_prubeh": "Odplavali jsme 8 × 100 m kraul.",
            },
        )

        self.assertRedirects(
            report_response,
            reverse("trainer_training_detail", args=(training.pk,)),
        )
        training.refresh_from_db()
        self.assertEqual(
            training.skutecny_prubeh,
            "Odplavali jsme 8 × 100 m kraul.",
        )

        attendance_response = self.client.post(
            reverse("trainer_training_detail", args=(training.pk,)),
            {
                "action": "save_attendance",
                "dochazka-TOTAL_FORMS": 1,
                "dochazka-INITIAL_FORMS": 1,
                "dochazka-MIN_NUM_FORMS": 0,
                "dochazka-MAX_NUM_FORMS": 500,
                "dochazka-0-plavec_id": swimmer.pk,
                "dochazka-0-stav": "pritomen",
            },
        )

        self.assertRedirects(
            attendance_response,
            reverse("trainer_training_detail", args=(training.pk,)),
        )
        attendance = Dochazka.objects.get(trenink=training, plavec=swimmer)
        self.assertEqual(attendance.stav, "pritomen")
        self.assertEqual(attendance.oznacil_trener, self.trainer)
        self.assertContains(
            self.client.get(reverse("trainer_training_detail", args=(training.pk,))),
            "Skutečná docházka",
        )

    def test_trainer_cannot_record_attendance_for_swimmer_outside_training_club(self):
        other_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Jiný klub docházky",
        )
        outside_user = User.objects.create_user(username="outside-attendance-swimmer")
        outside_swimmer = Plavec.objects.create(
            uzivatel=outside_user,
            pohlavi="muz",
            rok_narozeni=2011,
        )
        ClenstviKlubu.objects.create(
            klub=other_club,
            plavec=outside_swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today() - timedelta(days=5),
        )
        start = timezone.now() - timedelta(days=2)
        training = Trenink.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Docházka vlastního klubu",
            zacatek=start,
            konec=start + timedelta(hours=1),
        )

        response = self.client.post(
            reverse("trainer_training_detail", args=(training.pk,)),
            {
                "action": "save_attendance",
                "dochazka-TOTAL_FORMS": 1,
                "dochazka-INITIAL_FORMS": 1,
                "dochazka-MIN_NUM_FORMS": 0,
                "dochazka-MAX_NUM_FORMS": 500,
                "dochazka-0-plavec_id": outside_swimmer.pk,
                "dochazka-0-stav": StavDochazky.PRITOMEN,
            },
        )

        self.assertRedirects(
            response,
            reverse("trainer_training_detail", args=(training.pk,)),
        )
        self.assertFalse(Dochazka.objects.filter(trenink=training).exists())

    def test_trainer_cannot_record_actual_training_data_before_it_ends(self):
        start = timezone.now() + timedelta(days=1)
        training = Trenink.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Budoucí trénink",
            zacatek=start,
            konec=start + timedelta(hours=1),
        )

        response = self.client.post(
            reverse("trainer_training_detail", args=(training.pk,)),
            {
                "action": "save_report",
                "skutecny_prubeh": "Nemělo by se uložit.",
            },
        )

        self.assertRedirects(
            response,
            reverse("trainer_training_detail", args=(training.pk,)),
        )
        training.refresh_from_db()
        self.assertEqual(training.skutecny_prubeh, "")

    def test_swimmer_sees_completed_training_and_recorded_attendance(self):
        swimmer_user = User.objects.create_user(username="past-training-swimmer")
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today() - timedelta(days=10),
        )
        start = timezone.now() - timedelta(days=2)
        training = Trenink.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Historický trénink",
            zacatek=start,
            konec=start + timedelta(hours=1),
            plan="Plánované série",
            skutecny_prubeh="Skutečně odplavané série",
        )
        Dochazka.objects.create(
            trenink=training,
            plavec=swimmer,
            stav="pritomen",
            oznacil_trener=self.trainer,
            oznaceno_dne=timezone.now(),
        )
        self.client.force_login(swimmer_user)

        response = self.client.get(reverse("swimmer_dashboard"))

        self.assertContains(response, "Proběhlé tréninky")
        self.assertContains(response, "Historický trénink")
        self.assertContains(response, "Plánované série")
        self.assertContains(response, "Skutečně odplavané série")
        self.assertContains(response, "Přítomen")

    def test_trainer_dashboard_shows_only_active_assigned_clubs_and_swimmers(self):
        swimmer_user = User.objects.create_user(
            username="dashboard-swimmer",
            first_name="Eva",
            last_name="Plavcová",
        )
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )

        other_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Nepřiřazený klub",
        )
        other_swimmer_user = User.objects.create_user(username="other-dashboard-swimmer")
        other_swimmer = Plavec.objects.create(
            uzivatel=other_swimmer_user,
            pohlavi="muz",
            rok_narozeni=2011,
        )
        ClenstviKlubu.objects.create(
            klub=other_club,
            plavec=other_swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )

        response = self.client.get(reverse("coach_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Plavecký klub")
        self.assertContains(response, "Aktivní plavci:")
        self.assertContains(response, ">1</strong>")
        self.assertNotContains(response, "Nepřiřazený klub")
        self.assertNotContains(response, "other-dashboard-swimmer")

    def test_trainer_dashboard_counts_only_current_club_memberships(self):
        today = timezone.localdate()
        memberships = (
            ("current-member", today, None, StavClenstvi.AKTIVNI),
            (
                "future-member",
                today + timedelta(days=1),
                None,
                StavClenstvi.AKTIVNI,
            ),
            (
                "former-member",
                today - timedelta(days=30),
                today - timedelta(days=1),
                StavClenstvi.AKTIVNI,
            ),
            (
                "ended-status-member",
                today - timedelta(days=30),
                None,
                StavClenstvi.UKONCENE,
            ),
        )
        for username, start, end, status in memberships:
            user = User.objects.create_user(username=username)
            swimmer = Plavec.objects.create(
                uzivatel=user,
                pohlavi="zena",
                rok_narozeni=2012,
            )
            ClenstviKlubu.objects.create(
                klub=self.club,
                plavec=swimmer,
                vytvoril_trener=self.trainer,
                stav=status,
                zacatek_clenstvi=start,
                konec_clenstvi=end,
            )

        response = self.client.get(reverse("coach_dashboard"))

        self.assertEqual(response.status_code, 200)
        club = response.context["clubs"].get(pk=self.club.pk)
        self.assertEqual(club.active_swimmer_count, 1)

    def test_trainer_dashboard_hides_inactive_and_ended_club_assignments(self):
        inactive_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Neaktivní klub",
        )
        TreneriKlubu.objects.create(
            klub=inactive_club,
            trener=self.trainer,
            priradil_uzivatel=self.admin,
            zacatek_pusobeni=date.today(),
        )
        inactive_club.je_aktivni = False
        inactive_club.save(update_fields=("je_aktivni",))

        ended_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Ukončený klub",
        )
        TreneriKlubu.objects.create(
            klub=ended_club,
            trener=self.trainer,
            priradil_uzivatel=self.admin,
            zacatek_pusobeni=date(2020, 1, 1),
            konec_pusobeni=date.today() - timedelta(days=1),
        )

        response = self.client.get(reverse("coach_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Plavecký klub")
        self.assertNotContains(response, "Neaktivní klub")
        self.assertNotContains(response, "Ukončený klub")

    def test_non_trainer_cannot_open_trainer_dashboard(self):
        swimmer_user = User.objects.create_user(username="dashboard-non-trainer")
        self.client.force_login(swimmer_user)

        response = self.client.get(reverse("coach_dashboard"))

        self.assertRedirects(response, reverse("profile"))

    def test_trainer_profile_lists_active_swimmers_from_assigned_clubs_only(self):
        swimmer_user = User.objects.create_user(
            username="club-swimmer",
            first_name="Eva",
            last_name="Plavcová",
        )
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )

        other_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Jiný klub",
        )
        other_user = User.objects.create_user(
            username="other-swimmer",
            first_name="Petr",
            last_name="Jiný",
        )
        other_swimmer = Plavec.objects.create(
            uzivatel=other_user,
            pohlavi="muz",
            rok_narozeni=2011,
        )
        ClenstviKlubu.objects.create(
            klub=other_club,
            plavec=other_swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )

        response = self.client.get(reverse("profile"))

        self.assertContains(response, "Svěřenci")
        self.assertContains(response, "Eva Plavcová")
        self.assertContains(response, "Plavecký klub")
        self.assertContains(response, "Plavci v klubu")
        self.assertContains(response, 'data-bs-toggle="modal"')
        self.assertNotContains(response, "Petr Jiný")
        self.assertNotContains(response, "Jiný klub")

    def test_trainer_can_end_swimmer_membership_without_deleting_history_or_other_clubs(self):
        swimmer_user = User.objects.create_user(username="membership-removal-swimmer")
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        today = timezone.localdate()
        membership = ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=today - timedelta(days=30),
        )
        other_club = Klub.objects.create(
            mesto=self.club.mesto,
            vytvoril_uzivatel=self.admin,
            nazev="Další klub plavce",
        )
        TreneriKlubu.objects.create(
            klub=other_club,
            trener=self.trainer,
            priradil_uzivatel=self.admin,
            zacatek_pusobeni=today,
        )
        other_membership = ClenstviKlubu.objects.create(
            klub=other_club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=today - timedelta(days=10),
        )
        race_start = timezone.now() - timedelta(days=3)
        race = Zavod.objects.create(
            klub=self.club,
            vytvoril_trener=self.trainer,
            nazev="Historický závod při odebrání",
            zacatek=race_start,
            konec=race_start + timedelta(hours=2),
            misto="Praha",
            delka_bazenu_m=25,
        )
        discipline = Disciplina.objects.get(kod="volny-zpusob-100")
        category = VekovaKategorie.objects.get(kod="bez-vekoveho-omezeni")
        race_discipline = DisciplinyZavodu.objects.create(
            zavod=race,
            disciplina=discipline,
            vekova_kategorie=category,
            kategorie_pohlavi="otevrena",
            poradi=1,
        )
        registration = Registrace.objects.create(
            disciplina_zavodu=race_discipline,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
        )

        removal_url = reverse("end_swimmer_membership", args=(membership.pk,))
        self.assertEqual(self.client.get(removal_url).status_code, 405)
        response = self.client.post(removal_url)

        self.assertRedirects(response, reverse("profile"))
        membership.refresh_from_db()
        self.assertEqual(membership.stav, StavClenstvi.UKONCENE)
        self.assertEqual(membership.konec_clenstvi, today)
        self.assertIsNotNone(membership.ukoncen_dne)
        self.assertTrue(User.objects.filter(pk=swimmer_user.pk).exists())
        self.assertTrue(Plavec.objects.filter(pk=swimmer.pk).exists())
        self.assertTrue(Registrace.objects.filter(pk=registration.pk).exists())
        self.assertTrue(
            ClenstviKlubu.objects.filter(
                pk=other_membership.pk,
                stav=StavClenstvi.AKTIVNI,
                konec_clenstvi__isnull=True,
            ).exists()
        )

        profile_response = self.client.get(reverse("profile"))
        self.assertEqual(profile_response.status_code, 200)
        visible_membership_ids = {
            item.pk for item in profile_response.context["trainer_swimmers"]
        }
        self.assertNotIn(membership.pk, visible_membership_ids)
        self.assertIn(other_membership.pk, visible_membership_ids)

    def test_trainer_cannot_end_membership_in_unassigned_club(self):
        other_trainer_user = User.objects.create_user(username="unassigned-membership-trainer")
        other_trainer = Trener.objects.create(uzivatel=other_trainer_user)
        swimmer_user = User.objects.create_user(username="unassigned-membership-swimmer")
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="muz",
            rok_narozeni=2011,
        )
        membership = ClenstviKlubu.objects.create(
            klub=self.club,
            plavec=swimmer,
            vytvoril_trener=self.trainer,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=timezone.localdate() - timedelta(days=5),
        )
        self.client.force_login(other_trainer_user)

        response = self.client.post(
            reverse("end_swimmer_membership", args=(membership.pk,))
        )

        self.assertEqual(response.status_code, 404)
        membership.refresh_from_db()
        self.assertEqual(membership.stav, StavClenstvi.AKTIVNI)
        self.assertIsNone(membership.konec_clenstvi)
        self.assertIsNone(membership.ukoncen_dne)
        self.assertTrue(Trener.objects.filter(pk=other_trainer.pk).exists())

    def test_temporary_password_must_be_changed_before_access(self):
        user = User.objects.create_user(
            username="temporary",
            password="Current-Temporary-Password-915!",
        )
        profile = ProfilUctu.objects.create(
            uzivatel=user,
            vytvoril_uzivatel=self.admin,
            vyzaduje_zmenu_hesla=True,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("home"))

        self.assertRedirects(response, reverse("change_password"))
        self.assertEqual(
            self.client.get(reverse("change_password")).status_code,
            200,
        )

        response = self.client.post(
            reverse("change_password"),
            {
                "old_password": "Current-Temporary-Password-915!",
                "new_password1": "New-Personal-Password-204!",
                "new_password2": "New-Personal-Password-204!",
            },
        )

        self.assertRedirects(response, reverse("profile"))
        profile.refresh_from_db()
        user.refresh_from_db()
        self.assertFalse(profile.vyzaduje_zmenu_hesla)
        self.assertTrue(user.check_password("New-Personal-Password-204!"))


class AdminManagementTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="site-admin",
            password="AdminPassword-915!",
        )
        self.client.force_login(self.admin)

    def test_home_redirects_anonymous_user_to_login(self):
        self.client.logout()

        response = self.client.get(reverse("home"))

        self.assertRedirects(response, reverse("login"))

    def test_superuser_login_redirects_to_management_page(self):
        self.client.logout()

        response = self.client.post(
            reverse("login"),
            {"username": "site-admin", "password": "AdminPassword-915!"},
        )

        self.assertRedirects(response, reverse("admin_management"))

    def test_superuser_can_open_management_page(self):
        response = self.client.get(reverse("admin_management"))

        self.assertEqual(response.status_code, 200)

    def test_only_superusers_can_open_management_page(self):
        regular_user = User.objects.create_user(username="regular")
        self.client.force_login(regular_user)

        response = self.client.get(reverse("admin_management"))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            f"{reverse('profile')}?next=/sprava/",
        )

    def test_legacy_prototype_pages_redirect_regular_users_to_their_home(self):
        regular_user = User.objects.create_user(username="prototype-visitor")
        self.client.force_login(regular_user)
        legacy_urls = (
            reverse("zavody_list"),
            reverse("zavod_detail", kwargs={"pk": 1}),
            reverse("plavci_list"),
            reverse("plavec_detail", kwargs={"pk": 1}),
            reverse("kluby_list"),
            reverse("klub_detail", kwargs={"pk": 1}),
            reverse("treneri_list"),
            reverse("trener_detail", kwargs={"pk": 1}),
            reverse("stat_list"),
            reverse("stat_detail", kwargs={"pk": 1}),
            reverse("add_sverenek"),
            reverse("zapsat_plavce_na_zavod"),
            reverse("add_plavec_to_klub"),
        )

        for url in legacy_urls:
            with self.subTest(url=url):
                response = self.client.get(url)

                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.url, reverse("profile"))

    def test_legacy_prototype_pages_redirect_superusers_to_management(self):
        response = self.client.get(reverse("zavody_list"))

        self.assertRedirects(response, reverse("admin_management"))

    def test_legacy_prototype_pages_redirect_trainers_to_their_dashboard(self):
        trainer_user = User.objects.create_user(username="legacy-coach")
        Trener.objects.create(uzivatel=trainer_user)
        self.client.force_login(trainer_user)

        response = self.client.get(reverse("zavod_detail", kwargs={"pk": 1}))

        self.assertRedirects(response, reverse("coach_dashboard"))

    def test_legacy_prototype_pages_redirect_swimmers_to_their_dashboard(self):
        swimmer_user = User.objects.create_user(username="legacy-swimmer")
        Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        self.client.force_login(swimmer_user)

        response = self.client.get(reverse("plavec_detail", kwargs={"pk": 1}))

        self.assertRedirects(response, reverse("swimmer_dashboard"))

    def test_legacy_prototype_links_are_hidden_from_navigation(self):
        response = self.client.get(reverse("admin_management"))

        for route_name in (
            "zavody_list",
            "plavci_list",
            "treneri_list",
            "kluby_list",
            "stat_list",
        ):
            with self.subTest(route_name=route_name):
                self.assertNotContains(response, reverse(route_name))

    def test_superuser_can_create_club_and_location(self):
        response = self.client.post(
            reverse("admin_management"),
            {
                "action": "create_club",
                "nazev": "Plavecký klub",
                "stat_kod": "cze",
                "stat_nazev": "Česko",
                "mesto_nazev": "Praha",
                "datum_zalozeni": "",
                "popis": "",
            },
        )

        self.assertRedirects(response, reverse("admin_management"))
        club = Klub.objects.get(nazev="Plavecký klub")
        self.assertEqual(club.vytvoril_uzivatel, self.admin)
        self.assertEqual(club.mesto.nazev, "Praha")
        self.assertEqual(club.mesto.stat.kod, "CZE")

    def test_cannot_create_duplicate_club_in_same_city(self):
        country = Stat.objects.create(kod="CZE", nazev="Česko")
        city = Mesto.objects.create(stat=country, nazev="Praha")
        Klub.objects.create(
            mesto=city,
            vytvoril_uzivatel=self.admin,
            nazev="Plavecký klub",
        )

        response = self.client.post(
            reverse("admin_management"),
            {
                "action": "create_club",
                "nazev": "Plavecký klub",
                "stat_kod": "CZE",
                "stat_nazev": "Česko",
                "mesto_nazev": "Praha",
                "datum_zalozeni": "",
                "popis": "",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Klub.objects.filter(nazev="Plavecký klub").count(), 1)

    def test_superuser_can_create_trainer_and_assign_club(self):
        country = Stat.objects.create(kod="CZE", nazev="Česko")
        city = Mesto.objects.create(stat=country, nazev="Praha")
        club = Klub.objects.create(
            mesto=city,
            vytvoril_uzivatel=self.admin,
            nazev="Plavecký klub",
        )

        response = self.client.post(
            reverse("admin_management"),
            {
                "action": "create_trainer",
                "username": "coach",
                "first_name": "Jan",
                "last_name": "Trenér",
                "email": "coach@example.com",
                "pohlavi": "muz",
                "klub": club.pk,
                "password1": "Strong-Admin-Password-915!",
                "password2": "Strong-Admin-Password-915!",
            },
        )

        self.assertRedirects(response, reverse("admin_management"))
        user = User.objects.get(username="coach")
        trainer = Trener.objects.get(uzivatel=user)
        account_profile = ProfilUctu.objects.get(uzivatel=user)
        assignment = TreneriKlubu.objects.get(trener=trainer, klub=club)

        self.assertEqual(assignment.priradil_uzivatel, self.admin)
        self.assertTrue(account_profile.vyzaduje_zmenu_hesla)
        self.assertTrue(user.check_password("Strong-Admin-Password-915!"))

    def test_invalid_trainer_temporary_password_is_shown_in_czech(self):
        response = self.client.post(
            reverse("admin_management"),
            {
                "action": "create_trainer",
                "username": "weak-coach",
                "first_name": "Jan",
                "last_name": "Trenér",
                "email": "",
                "pohlavi": "",
                "klub": "",
                "password1": "12345678",
                "password2": "12345678",
            },
        )

        self.assertEqual(response.status_code, 200)
        form = response.context["trainer_form"]
        self.assertIn("password2", form.errors)
        self.assertContains(response, "Dočasné heslo")
        for error in form.errors["password2"]:
            self.assertContains(response, str(error))
        self.assertNotContains(response, "Your password")
        self.assertFalse(User.objects.filter(username="weak-coach").exists())

    def test_swimmer_profile_displays_club_membership(self):
        country = Stat.objects.create(kod="CZE", nazev="Česko")
        city = Mesto.objects.create(stat=country, nazev="Praha")
        club = Klub.objects.create(
            mesto=city,
            vytvoril_uzivatel=self.admin,
            nazev="Plavecký klub",
            popis="Klubový popis",
        )
        swimmer_user = User.objects.create_user(username="profile-swimmer")
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        ClenstviKlubu.objects.create(
            klub=club,
            plavec=swimmer,
            vytvoril_trener=Trener.objects.create(
                uzivatel=User.objects.create_user(username="profile-coach")
            ),
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )
        self.client.force_login(swimmer_user)

        response = self.client.get(reverse("profile"))

        self.assertContains(response, "Plavecký klub")
        self.assertContains(response, "Členství jako plavec")
        self.assertContains(response, 'data-bs-target="#klub-modal-')
        self.assertContains(response, "Klubový popis")

    def test_swimmer_profile_separates_rsvp_counts_from_actual_training_attendance(self):
        country = Stat.objects.create(kod="CZE", nazev="Česko")
        city = Mesto.objects.create(stat=country, nazev="Praha")
        club = Klub.objects.create(
            mesto=city,
            vytvoril_uzivatel=self.admin,
            nazev="Docházkový klub",
        )
        trainer = Trener.objects.create(
            uzivatel=User.objects.create_user(username="attendance-profile-coach")
        )
        swimmer_user = User.objects.create_user(username="attendance-profile-swimmer")
        swimmer = Plavec.objects.create(
            uzivatel=swimmer_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        now = timezone.now()
        completed_start = now - timedelta(days=3)
        attended_training = Trenink.objects.create(
            klub=club,
            vytvoril_trener=trainer,
            nazev="Trénink skutečná účast",
            zacatek=completed_start,
            konec=completed_start + timedelta(hours=1),
        )
        missed_start = now - timedelta(days=2)
        missed_training = Trenink.objects.create(
            klub=club,
            vytvoril_trener=trainer,
            nazev="Trénink skutečná absence",
            zacatek=missed_start,
            konec=missed_start + timedelta(hours=1),
        )
        excused_start = now - timedelta(days=1)
        excused_training = Trenink.objects.create(
            klub=club,
            vytvoril_trener=trainer,
            nazev="Trénink omluvená absence",
            zacatek=excused_start,
            konec=excused_start + timedelta(hours=1),
        )
        future_start = now + timedelta(days=1)
        future_training = Trenink.objects.create(
            klub=club,
            vytvoril_trener=trainer,
            nazev="Budoucí trénink",
            zacatek=future_start,
            konec=future_start + timedelta(hours=1),
        )
        OdpovedUcastiTreninku.objects.create(
            trenink=attended_training,
            plavec=swimmer,
            odpoved=OdpovedNaTrenink.PRIJDU,
        )
        OdpovedUcastiTreninku.objects.create(
            trenink=missed_training,
            plavec=swimmer,
            odpoved=OdpovedNaTrenink.NEPRIJDU,
        )
        OdpovedUcastiTreninku.objects.create(
            trenink=future_training,
            plavec=swimmer,
            odpoved=OdpovedNaTrenink.PRIJDU,
        )
        Dochazka.objects.create(
            trenink=attended_training,
            plavec=swimmer,
            stav=StavDochazky.PRITOMEN,
            oznacil_trener=trainer,
            oznaceno_dne=now,
        )
        Dochazka.objects.create(
            trenink=missed_training,
            plavec=swimmer,
            stav=StavDochazky.NEPRITOMEN,
            oznacil_trener=trainer,
            oznaceno_dne=now,
        )
        Dochazka.objects.create(
            trenink=excused_training,
            plavec=swimmer,
            stav=StavDochazky.OMLUVEN,
            oznacil_trener=trainer,
            oznaceno_dne=now,
        )
        self.client.force_login(swimmer_user)

        response = self.client.get(reverse("profile"))

        self.assertEqual(response.status_code, 200)
        attendance = response.context["swimmer_attendance"]
        self.assertEqual(attendance["prijdu_count"], 1)
        self.assertEqual(attendance["neprijdu_count"], 1)
        self.assertEqual(
            list(
                attendance["attended_trainings"].values_list(
                    "trenink_id",
                    flat=True,
                )
            ),
            [attended_training.pk],
        )
        self.assertEqual(
            set(
                attendance["missed_trainings"].values_list(
                    "trenink_id",
                    flat=True,
                )
            ),
            {missed_training.pk, excused_training.pk},
        )
        self.assertContains(response, "Docházka na tréninky")
        self.assertContains(response, "Trénink skutečná účast")
        self.assertContains(response, "Trénink skutečná absence")
        self.assertContains(response, "Trénink omluvená absence")
        self.assertNotContains(response, "Budoucí trénink")

    def test_swimmer_club_modal_shows_active_club_roster_only(self):
        country = Stat.objects.create(kod="CZE", nazev="Česko")
        city = Mesto.objects.create(stat=country, nazev="Praha")
        club = Klub.objects.create(
            mesto=city,
            vytvoril_uzivatel=self.admin,
            nazev="Plavecký klub",
            datum_zalozeni=date(2000, 5, 1),
            popis="Klubový popis",
        )
        current_user = User.objects.create_user(username="current-swimmer")
        current_swimmer = Plavec.objects.create(
            uzivatel=current_user,
            pohlavi="zena",
            rok_narozeni=2012,
        )
        coach = Trener.objects.create(
            uzivatel=User.objects.create_user(username="roster-coach")
        )
        ClenstviKlubu.objects.create(
            klub=club,
            plavec=current_swimmer,
            vytvoril_trener=coach,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )

        teammate_user = User.objects.create_user(
            username="teammate",
            first_name="Eva",
            last_name="Spoluplavkyně",
        )
        teammate = Plavec.objects.create(
            uzivatel=teammate_user,
            pohlavi="zena",
            rok_narozeni=2011,
        )
        ClenstviKlubu.objects.create(
            klub=club,
            plavec=teammate,
            vytvoril_trener=coach,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )

        former_user = User.objects.create_user(
            username="former-swimmer",
            first_name="Petr",
            last_name="Bývalý",
        )
        former_swimmer = Plavec.objects.create(
            uzivatel=former_user,
            pohlavi="muz",
            rok_narozeni=2010,
        )
        ClenstviKlubu.objects.create(
            klub=club,
            plavec=former_swimmer,
            vytvoril_trener=coach,
            stav=StavClenstvi.UKONCENE,
            zacatek_clenstvi=date(2020, 1, 1),
            konec_clenstvi=date(2022, 1, 1),
        )

        other_club = Klub.objects.create(
            mesto=city,
            vytvoril_uzivatel=self.admin,
            nazev="Jiný klub",
        )
        unrelated_user = User.objects.create_user(
            username="unrelated-swimmer",
            first_name="Jan",
            last_name="Cizí",
        )
        unrelated_swimmer = Plavec.objects.create(
            uzivatel=unrelated_user,
            pohlavi="muz",
            rok_narozeni=2011,
        )
        ClenstviKlubu.objects.create(
            klub=other_club,
            plavec=unrelated_swimmer,
            vytvoril_trener=coach,
            stav=StavClenstvi.AKTIVNI,
            zacatek_clenstvi=date.today(),
        )

        self.client.force_login(current_user)
        response = self.client.get(reverse("profile"))

        self.assertContains(response, "Plavecký klub")
        self.assertContains(response, "Klubový popis")
        self.assertContains(response, "Eva Spoluplavkyně")
        self.assertNotContains(response, "Petr Bývalý")
        self.assertNotContains(response, "Jan Cizí")
        self.assertNotContains(response, "Jiný klub")

    def test_cannot_assign_trainer_to_same_active_club_twice(self):
        country = Stat.objects.create(kod="CZE", nazev="Česko")
        city = Mesto.objects.create(stat=country, nazev="Praha")
        club = Klub.objects.create(
            mesto=city,
            vytvoril_uzivatel=self.admin,
            nazev="Plavecký klub",
        )
        trainer_user = User.objects.create_user(username="coach")
        trainer = Trener.objects.create(uzivatel=trainer_user)
        TreneriKlubu.objects.create(
            trener=trainer,
            klub=club,
            priradil_uzivatel=self.admin,
            zacatek_pusobeni=date.today(),
        )

        response = self.client.post(
            reverse("admin_management"),
            {
                "action": "assign_trainer",
                "trener": trainer.pk,
                "klub": club.pk,
                "zacatek_pusobeni": date.today().isoformat(),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(TreneriKlubu.objects.filter(trener=trainer, klub=club).count(), 1)
