from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import (
    ClenstviKlubu,
    Klub,
    Mesto,
    Plavec,
    ProfilUctu,
    StavClenstvi,
    Stat,
    Trener,
    TreneriKlubu,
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

    def test_legacy_prototype_pages_are_unavailable_to_regular_users(self):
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
                self.assertTrue(response.url.startswith(reverse("login")))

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
