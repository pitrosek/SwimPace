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
