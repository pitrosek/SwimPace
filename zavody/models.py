from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class PohlaviOsoby(models.TextChoices):
    MUZ = "muz", "Muž"
    ZENA = "zena", "Žena"
    NEUVEDENO = "neuvedeno", "Neuvedeno"


class KategoriePohlavi(models.TextChoices):
    MUZ = "muz", "Muži"
    ZENA = "zena", "Ženy"
    SMISENY = "smiseny", "Smíšený"
    OTEVRENA = "otevrena", "Otevřená"


class StavClenstvi(models.TextChoices):
    AKTIVNI = "aktivni", "Aktivní"
    UKONCENE = "ukoncene", "Ukončené"


class StylPlavani(models.TextChoices):
    VOLNY_ZPUSOB = "volny_zpusob", "Volný způsob"
    ZNAK = "znak", "Znak"
    PRSA = "prsa", "Prsa"
    MOTYLEK = "motylek", "Motýlek"
    POLOHOVY_ZAVOD = "polohovy_zavod", "Polohový závod"


class TypDiscipliny(models.TextChoices):
    INDIVIDUALNI = "individualni", "Individuální"
    STAFETA = "stafeta", "Štafeta"


class StavRegistrace(models.TextChoices):
    PRIHLASEN = "prihlasen", "Přihlášen"
    ODHLASEN = "odhlasen", "Odhlášen"
    NENASTOUPIL = "nenastoupil", "Nenastoupil"


class TypCastiZavodu(models.TextChoices):
    ROZPLAVBA = "rozplavba", "Rozplavba"
    SEMIFINALE = "semifinale", "Semifinále"
    FINALE = "finale", "Finále"


class StavVysledku(models.TextChoices):
    PLATNY = "platny", "Platný"
    NEDOKONCIL = "nedokoncil", "Nedokončil"
    DISKVALIFIKOVAN = "diskvalifikovan", "Diskvalifikován"
    BEZ_VYSLEDKU = "bez_vysledku", "Bez výsledku"


class StavDochazky(models.TextChoices):
    PRIHLASEN = "prihlasen", "Přihlášen"
    PRITOMEN = "pritomen", "Přítomen"
    NEPRITOMEN = "nepritomen", "Nepřítomen"
    OMLUVEN = "omluven", "Omluven"


class OdpovedNaTrenink(models.TextChoices):
    PRIJDU = "prijdu", "Přijdu"
    NEPRIJDU = "neprijdu", "Nepřijdu"


class ProfilUctu(models.Model):
    uzivatel = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="profil_uctu"
    )
    vytvoril_uzivatel = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="vytvorene_ucty",
    )
    vyzaduje_zmenu_hesla = models.BooleanField(default=True)
    vytvoreno = models.DateTimeField(auto_now_add=True)
    upraveno = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "profil_uctu"
        verbose_name = "Profil účtu"
        verbose_name_plural = "Profily účtů"


class Stat(models.Model):
    kod = models.CharField(max_length=3, unique=True)
    nazev = models.CharField(max_length=100, unique=True)

    class Meta:
        db_table = "stat"
        verbose_name = "Stát"
        verbose_name_plural = "Státy"
        ordering = ("nazev",)

    def __str__(self):
        return self.nazev


class Mesto(models.Model):
    stat = models.ForeignKey(Stat, on_delete=models.CASCADE, related_name="mesta")
    nazev = models.CharField(max_length=100)

    class Meta:
        db_table = "mesto"
        verbose_name = "Město"
        verbose_name_plural = "Města"
        ordering = ("stat__nazev", "nazev")
        constraints = [
            models.UniqueConstraint(fields=("stat", "nazev"), name="uniq_mesto_stat_nazev"),
        ]

    def __str__(self):
        return f"{self.nazev} ({self.stat.nazev})"


class Klub(models.Model):
    mesto = models.ForeignKey(Mesto, on_delete=models.PROTECT, related_name="kluby")
    vytvoril_uzivatel = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="vytvorene_kluby",
    )
    nazev = models.CharField(max_length=150)
    datum_zalozeni = models.DateField(blank=True, null=True)
    popis = models.TextField(blank=True)
    je_aktivni = models.BooleanField(default=True)
    vytvoreno = models.DateTimeField(auto_now_add=True)
    upraveno = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "klub"
        verbose_name = "Klub"
        verbose_name_plural = "Kluby"
        ordering = ("nazev",)
        constraints = [
            models.UniqueConstraint(fields=("mesto", "nazev"), name="uniq_klub_mesto_nazev"),
        ]

    def __str__(self):
        return self.nazev


class Plavec(models.Model):
    uzivatel = models.OneToOneField(
        User, on_delete=models.PROTECT, related_name="profil_plavce"
    )
    stat = models.ForeignKey(
        Stat, on_delete=models.SET_NULL, blank=True, null=True, related_name="plavci"
    )
    pohlavi = models.CharField(max_length=12, choices=PohlaviOsoby.choices)
    rok_narozeni = models.PositiveIntegerField(
        validators=[
            MinValueValidator(1900),
            MaxValueValidator(2100),
        ]
    )
    vyska_cm = models.DecimalField(
        max_digits=5, decimal_places=2, blank=True, null=True,
        validators=[MinValueValidator(50), MaxValueValidator(250)],
    )
    vaha_kg = models.DecimalField(
        max_digits=5, decimal_places=2, blank=True, null=True,
        validators=[MinValueValidator(20), MaxValueValidator(300)],
    )
    foto = models.CharField(max_length=255, blank=True)
    vytvoreno = models.DateTimeField(auto_now_add=True)
    upraveno = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "plavec"
        verbose_name = "Plavec"
        verbose_name_plural = "Plavci"

    @property
    def jmeno(self):
        return self.uzivatel.first_name

    @property
    def prijmeni(self):
        return self.uzivatel.last_name

    def __str__(self):
        return f"{self.uzivatel.first_name} {self.uzivatel.last_name}".strip()


class Trener(models.Model):
    uzivatel = models.OneToOneField(
        User, on_delete=models.PROTECT, related_name="profil_trenera"
    )
    stat = models.ForeignKey(
        Stat, on_delete=models.SET_NULL, blank=True, null=True, related_name="treneri"
    )
    pohlavi = models.CharField(
        max_length=12, choices=PohlaviOsoby.choices, blank=True
    )
    foto = models.CharField(max_length=255, blank=True)
    vytvoreno = models.DateTimeField(auto_now_add=True)
    upraveno = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "trener"
        verbose_name = "Trenér"
        verbose_name_plural = "Trenéři"

    @property
    def jmeno(self):
        return self.uzivatel.first_name

    @property
    def prijmeni(self):
        return self.uzivatel.last_name

    def __str__(self):
        return f"{self.uzivatel.first_name} {self.uzivatel.last_name}".strip()


class TreneriKlubu(models.Model):
    klub = models.ForeignKey(Klub, on_delete=models.CASCADE, related_name="působeni_treneru")
    trener = models.ForeignKey(Trener, on_delete=models.CASCADE, related_name="působeni_v_klubech")
    priradil_uzivatel = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="prirazeni_treneru_klubum",
    )
    zacatek_pusobeni = models.DateField()
    konec_pusobeni = models.DateField(blank=True, null=True)
    je_aktivni = models.BooleanField(default=True)
    vytvoreno = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "treneri_klubu"
        verbose_name = "Působení trenéra v klubu"
        verbose_name_plural = "Působení trenérů v klubech"
        constraints = [
            models.UniqueConstraint(
                fields=("klub", "trener", "zacatek_pusobeni"),
                name="uniq_trener_klub_zacatek",
            ),
            models.CheckConstraint(
                condition=models.Q(konec_pusobeni__isnull=True)
                | models.Q(konec_pusobeni__gte=models.F("zacatek_pusobeni")),
                name="chk_trener_pusobeni_interval",
            ),
        ]

    def __str__(self):
        return f"{self.trener} - {self.klub}"


class ClenstviKlubu(models.Model):
    klub = models.ForeignKey(Klub, on_delete=models.CASCADE, related_name="clenstvi")
    plavec = models.ForeignKey(Plavec, on_delete=models.PROTECT, related_name="clenstvi")
    vytvoril_trener = models.ForeignKey(
        Trener, on_delete=models.PROTECT, related_name="vytvorena_clenstvi"
    )
    stav = models.CharField(
        max_length=12, choices=StavClenstvi.choices, default=StavClenstvi.AKTIVNI
    )
    zacatek_clenstvi = models.DateField()
    konec_clenstvi = models.DateField(blank=True, null=True)
    pridan_dne = models.DateTimeField(auto_now_add=True)
    ukoncen_dne = models.DateTimeField(blank=True, null=True)
    poznamka = models.TextField(blank=True)
    vytvoreno = models.DateTimeField(auto_now_add=True)
    upraveno = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "clenstvi_klubu"
        verbose_name = "Členství klubu"
        verbose_name_plural = "Členství klubů"
        constraints = [
            models.UniqueConstraint(
                fields=("klub", "plavec", "zacatek_clenstvi"),
                name="uniq_clenstvi_klub_plavec_zacatek",
            ),
            models.CheckConstraint(
                condition=models.Q(konec_clenstvi__isnull=True)
                | models.Q(konec_clenstvi__gte=models.F("zacatek_clenstvi")),
                name="chk_clenstvi_interval",
            ),
        ]

    def clean(self):
        super().clean()
        if not self.klub_id or not self.plavec_id or not self.zacatek_clenstvi:
            return

        overlapping_memberships = ClenstviKlubu.objects.filter(
            klub_id=self.klub_id,
            plavec_id=self.plavec_id,
        )
        if self.pk:
            overlapping_memberships = overlapping_memberships.exclude(pk=self.pk)

        overlapping_memberships = overlapping_memberships.filter(
            models.Q(konec_clenstvi__isnull=True)
            | models.Q(konec_clenstvi__gte=self.zacatek_clenstvi)
        )
        if self.konec_clenstvi:
            overlapping_memberships = overlapping_memberships.filter(
                zacatek_clenstvi__lte=self.konec_clenstvi
            )

        if overlapping_memberships.exists():
            raise ValidationError(
                {
                    "zacatek_clenstvi": (
                        "Členství stejného plavce ve stejném klubu se nesmí "
                        "časově překrývat."
                    )
                }
            )

    def __str__(self):
        return f"{self.plavec} - {self.klub}"


class Disciplina(models.Model):
    kod = models.CharField(max_length=50, unique=True)
    nazev = models.CharField(max_length=150)
    styl = models.CharField(max_length=20, choices=StylPlavani.choices)
    delka_m = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    typ = models.CharField(
        max_length=16, choices=TypDiscipliny.choices, default=TypDiscipliny.INDIVIDUALNI
    )
    je_aktivni = models.BooleanField(default=True)
    vytvoreno = models.DateTimeField(auto_now_add=True)
    upraveno = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "disciplina"
        verbose_name = "Disciplína"
        verbose_name_plural = "Disciplíny"
        constraints = [
            models.UniqueConstraint(
                fields=("styl", "delka_m", "typ"), name="uniq_disciplina_styl_delka_typ"
            ),
        ]

    def __str__(self):
        return self.nazev


class VekovaKategorie(models.Model):
    kod = models.CharField(max_length=30, unique=True)
    nazev = models.CharField(max_length=100)
    minimalni_vek = models.PositiveIntegerField(blank=True, null=True)
    maximalni_vek = models.PositiveIntegerField(blank=True, null=True)
    vytvoreno = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "vekova_kategorie"
        verbose_name = "Věková kategorie"
        verbose_name_plural = "Věkové kategorie"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(maximalni_vek__isnull=True)
                | models.Q(minimalni_vek__isnull=True)
                | models.Q(maximalni_vek__gte=models.F("minimalni_vek")),
                name="chk_vekova_kategorie_interval",
            ),
        ]

    def __str__(self):
        return self.nazev


class Zavod(models.Model):
    klub = models.ForeignKey(Klub, on_delete=models.CASCADE, related_name="zavody")
    vytvoril_trener = models.ForeignKey(
        Trener, on_delete=models.PROTECT, related_name="vytvorene_zavody"
    )
    nazev = models.CharField(max_length=150)
    zacatek = models.DateTimeField()
    konec = models.DateTimeField()
    misto = models.CharField(max_length=200)
    delka_bazenu_m = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )
    popis = models.TextField(blank=True)
    je_verejny = models.BooleanField(default=False)
    vytvoreno = models.DateTimeField(auto_now_add=True)
    upraveno = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "zavod"
        verbose_name = "Závod"
        verbose_name_plural = "Závody"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(konec__gt=models.F("zacatek")),
                name="chk_zavod_interval",
            ),
        ]

    @property
    def datum(self):
        return self.zacatek.date()

    @property
    def cas_zahajeni(self):
        return self.zacatek.time()

    def __str__(self):
        return self.nazev


class DisciplinyZavodu(models.Model):
    zavod = models.ForeignKey(Zavod, on_delete=models.CASCADE, related_name="discipliny")
    disciplina = models.ForeignKey(Disciplina, on_delete=models.PROTECT, related_name="zavody")
    vekova_kategorie = models.ForeignKey(
        VekovaKategorie, on_delete=models.PROTECT,
        related_name="discipliny_zavodu",
    )
    kategorie_pohlavi = models.CharField(
        max_length=12, choices=KategoriePohlavi.choices, blank=True
    )
    poradi = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    cislo_discipliny = models.PositiveIntegerField(blank=True, null=True)
    planovany_zacatek = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "discipliny_zavodu"
        verbose_name = "Disciplína závodu"
        verbose_name_plural = "Disciplíny závodu"
        constraints = [
            models.UniqueConstraint(
                fields=("zavod", "poradi"), name="uniq_disciplina_zavodu_poradi"
            ),
            models.UniqueConstraint(
                fields=("zavod", "disciplina", "vekova_kategorie", "kategorie_pohlavi"),
                name="uniq_disc_zavodu_kategorie",
            ),
        ]

    @property
    def zacatek(self):
        return self.planovany_zacatek

    def __str__(self):
        return f"{self.disciplina.nazev} - {self.zavod.nazev}"


class CastZavodu(models.Model):
    disciplina_zavodu = models.ForeignKey(
        DisciplinyZavodu, on_delete=models.CASCADE, related_name="casti"
    )
    typ = models.CharField(max_length=12, choices=TypCastiZavodu.choices)
    cislo = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    pocet_drah = models.PositiveIntegerField(
        blank=True, null=True, validators=[MinValueValidator(1), MaxValueValidator(20)]
    )
    zacatek = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "cast_zavodu"
        verbose_name = "Část závodu"
        verbose_name_plural = "Části závodu"
        constraints = [
            models.UniqueConstraint(
                fields=("disciplina_zavodu", "typ", "cislo"),
                name="uniq_cast_disciplina_typ_cislo",
            ),
        ]


class Stafeta(models.Model):
    klub = models.ForeignKey(Klub, on_delete=models.CASCADE, related_name="stafety")
    zavod = models.ForeignKey(Zavod, on_delete=models.CASCADE, related_name="stafety")
    vytvoril_trener = models.ForeignKey(
        Trener, on_delete=models.PROTECT, related_name="vytvorene_stafety"
    )
    nazev = models.CharField(max_length=100)
    vytvoreno = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "stafeta"
        verbose_name = "Štafeta"
        verbose_name_plural = "Štafety"
        constraints = [
            models.UniqueConstraint(
                fields=("zavod", "klub", "nazev"), name="uniq_stafeta_zavod_klub_nazev"
            ),
        ]

    def __str__(self):
        return self.nazev


class ClenStafety(models.Model):
    stafeta = models.ForeignKey(Stafeta, on_delete=models.CASCADE, related_name="clenove")
    plavec = models.ForeignKey(Plavec, on_delete=models.CASCADE, related_name="stafety")
    poradi = models.PositiveIntegerField(validators=[MinValueValidator(1), MaxValueValidator(20)])

    class Meta:
        db_table = "clen_stafety"
        verbose_name = "Člen štafety"
        verbose_name_plural = "Členové štafety"
        constraints = [
            models.UniqueConstraint(fields=("stafeta", "plavec"), name="uniq_clen_stafety"),
            models.UniqueConstraint(fields=("stafeta", "poradi"), name="uniq_poradi_stafety"),
        ]


class Registrace(models.Model):
    disciplina_zavodu = models.ForeignKey(
        DisciplinyZavodu, on_delete=models.CASCADE, related_name="registrace"
    )
    plavec = models.ForeignKey(
        Plavec, on_delete=models.CASCADE, blank=True, null=True, related_name="registrace"
    )
    stafeta = models.ForeignKey(
        Stafeta, on_delete=models.CASCADE, blank=True, null=True, related_name="registrace"
    )
    vytvoril_trener = models.ForeignKey(
        Trener, on_delete=models.PROTECT, related_name="vytvorene_registrace"
    )
    stav = models.CharField(
        max_length=16, choices=StavRegistrace.choices, default=StavRegistrace.PRIHLASEN
    )
    startovni_cislo = models.CharField(max_length=30, blank=True)
    cislo_rozplavby = models.PositiveIntegerField(blank=True, null=True)
    prihlaseny_cas_setiny = models.PositiveIntegerField(blank=True, null=True)
    vytvoreno = models.DateTimeField(auto_now_add=True)
    upraveno = models.DateTimeField(auto_now=True)
    poznamka = models.TextField(blank=True)

    class Meta:
        db_table = "registrace"
        verbose_name = "Registrace"
        verbose_name_plural = "Registrace"
        constraints = [
            models.CheckConstraint(
                condition=(models.Q(plavec__isnull=False, stafeta__isnull=True)
                           | models.Q(plavec__isnull=True, stafeta__isnull=False)),
                name="chk_registrace_prave_jeden_ucastnik",
            ),
            models.UniqueConstraint(
                fields=("disciplina_zavodu", "plavec"), name="uniq_registrace_plavec"
            ),
            models.UniqueConstraint(
                fields=("disciplina_zavodu", "stafeta"), name="uniq_registrace_stafeta"
            ),
            models.CheckConstraint(
                condition=models.Q(cislo_rozplavby__isnull=True)
                | models.Q(cislo_rozplavby__gte=1),
                name="chk_registrace_kladne_cislo_rozplavby",
            ),
        ]

    def __str__(self):
        return str(self.plavec or self.stafeta)

    @property
    def prihlaseny_cas_formatovany(self):
        if self.prihlaseny_cas_setiny is None:
            return ""
        minutes, remaining_hundredths = divmod(self.prihlaseny_cas_setiny, 6000)
        seconds, hundredths = divmod(remaining_hundredths, 100)
        if minutes:
            return f"{minutes}:{seconds:02d}.{hundredths:02d}"
        return f"{seconds}.{hundredths:02d}"


class Vysledek(models.Model):
    registrace = models.ForeignKey(
        Registrace, on_delete=models.CASCADE, related_name="vysledky"
    )
    cast_zavodu = models.ForeignKey(
        CastZavodu, on_delete=models.CASCADE, related_name="vysledky"
    )
    draha = models.PositiveIntegerField(
        blank=True, null=True, validators=[MinValueValidator(1), MaxValueValidator(20)]
    )
    stav = models.CharField(
        max_length=16, choices=StavVysledku.choices, default=StavVysledku.PLATNY
    )
    cas_setiny = models.PositiveIntegerField(blank=True, null=True)
    umisteni = models.PositiveIntegerField(
        blank=True, null=True, validators=[MinValueValidator(1)]
    )
    body = models.DecimalField(
        max_digits=7, decimal_places=2, blank=True, null=True,
        validators=[MinValueValidator(0), MaxValueValidator(99999)],
    )
    poznamka = models.TextField(blank=True)
    zadal_trener = models.ForeignKey(
        Trener, on_delete=models.PROTECT, related_name="zadane_vysledky"
    )
    je_zverejneny = models.BooleanField(default=False)
    vytvoreno = models.DateTimeField(auto_now_add=True)
    upraveno = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "vysledek"
        verbose_name = "Výsledek"
        verbose_name_plural = "Výsledky"
        constraints = [
            models.UniqueConstraint(
                fields=("registrace", "cast_zavodu"), name="uniq_vysledek_registrace_cast"
            ),
            models.UniqueConstraint(
                fields=("cast_zavodu", "draha"),
                name="uniq_draha_cast",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(stav=StavVysledku.PLATNY, cas_setiny__isnull=False)
                    | ~models.Q(stav=StavVysledku.PLATNY)
                ),
                name="chk_vysledek_platny_ma_cas",
            ),
        ]

    @property
    def cas_formatovany(self):
        if self.cas_setiny is None:
            return ""
        minutes, remaining_hundredths = divmod(self.cas_setiny, 6000)
        seconds, hundredths = divmod(remaining_hundredths, 100)
        if minutes:
            return f"{minutes}:{seconds:02d}.{hundredths:02d}"
        return f"{seconds}.{hundredths:02d}"


class Trenink(models.Model):
    klub = models.ForeignKey(Klub, on_delete=models.CASCADE, related_name="treninky")
    vytvoril_trener = models.ForeignKey(
        Trener, on_delete=models.PROTECT, related_name="vytvorene_treninky"
    )
    nazev = models.CharField(max_length=150)
    zacatek = models.DateTimeField()
    konec = models.DateTimeField()
    misto = models.CharField(max_length=200, blank=True)
    popis = models.TextField(blank=True)
    plan = models.TextField(blank=True)
    skutecny_prubeh = models.TextField(blank=True)
    vytvoreno = models.DateTimeField(auto_now_add=True)
    upraveno = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "trenink"
        verbose_name = "Trénink"
        verbose_name_plural = "Tréninky"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(konec__gt=models.F("zacatek")),
                name="chk_trenink_interval",
            ),
        ]


class OdpovedUcastiTreninku(models.Model):
    trenink = models.ForeignKey(
        Trenink, on_delete=models.CASCADE, related_name="odpovedi_ucasti"
    )
    plavec = models.ForeignKey(
        Plavec, on_delete=models.CASCADE, related_name="odpovedi_na_treninky"
    )
    odpoved = models.CharField(max_length=8, choices=OdpovedNaTrenink.choices)
    zmeneno_dne = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "odpoved_ucasti_treninku"
        verbose_name = "Odpověď na účast tréninku"
        verbose_name_plural = "Odpovědi na účast tréninku"
        constraints = [
            models.UniqueConstraint(
                fields=("trenink", "plavec"),
                name="uniq_odpoved_trenink_plavec",
            ),
        ]


class Dochazka(models.Model):
    trenink = models.ForeignKey(Trenink, on_delete=models.CASCADE, related_name="dochazka")
    plavec = models.ForeignKey(Plavec, on_delete=models.CASCADE, related_name="dochazka")
    stav = models.CharField(
        max_length=12, choices=StavDochazky.choices, default=StavDochazky.PRIHLASEN
    )
    poznamka = models.TextField(blank=True)
    oznacil_trener = models.ForeignKey(
        Trener, on_delete=models.SET_NULL, blank=True, null=True, related_name="oznacena_dochazka"
    )
    oznaceno_dne = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "dochazka"
        verbose_name = "Docházka"
        verbose_name_plural = "Docházky"
        constraints = [
            models.UniqueConstraint(fields=("trenink", "plavec"), name="uniq_dochazka_trenink_plavec"),
        ]
