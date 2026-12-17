from django.contrib import admin

from .models import (
    CastZavodu,
    ClenStafety,
    ClenstviKlubu,
    Disciplina,
    DisciplinyZavodu,
    Dochazka,
    Klub,
    Mesto,
    OdpovedUcastiTreninku,
    Plavec,
    ProfilUctu,
    Registrace,
    Stafeta,
    Stat,
    Trener,
    TreneriKlubu,
    Trenink,
    VekovaKategorie,
    Vysledek,
    Zavod,
)


@admin.register(Stat)
class StatAdmin(admin.ModelAdmin):
    list_display = ("kod", "nazev")
    search_fields = ("kod", "nazev")


@admin.register(Mesto)
class MestoAdmin(admin.ModelAdmin):
    list_display = ("nazev", "stat")
    list_filter = ("stat",)
    search_fields = ("nazev",)


@admin.register(Klub)
class KlubAdmin(admin.ModelAdmin):
    list_display = ("nazev", "mesto", "vytvoril_uzivatel", "je_aktivni", "datum_zalozeni")
    list_filter = ("je_aktivni", "mesto__stat")
    search_fields = ("nazev", "mesto__nazev")


@admin.register(Plavec)
class PlavecAdmin(admin.ModelAdmin):
    list_display = ("uzivatel", "pohlavi", "rok_narozeni", "stat")
    list_filter = ("pohlavi", "stat")
    search_fields = ("uzivatel__username", "uzivatel__first_name", "uzivatel__last_name")


@admin.register(Trener)
class TrenerAdmin(admin.ModelAdmin):
    list_display = ("uzivatel", "pohlavi", "stat")
    list_filter = ("pohlavi", "stat")
    search_fields = ("uzivatel__username", "uzivatel__first_name", "uzivatel__last_name")


@admin.register(TreneriKlubu)
class TreneriKlubuAdmin(admin.ModelAdmin):
    list_display = ("trener", "klub", "priradil_uzivatel", "zacatek_pusobeni", "konec_pusobeni", "je_aktivni")
    list_filter = ("je_aktivni", "klub")
    search_fields = ("trener__uzivatel__username", "klub__nazev")


admin.site.register(ClenstviKlubu)
admin.site.register(ProfilUctu)


@admin.register(Disciplina)
class DisciplinaAdmin(admin.ModelAdmin):
    list_display = ("kod", "nazev", "styl", "delka_m", "typ", "je_aktivni")
    list_filter = ("styl", "typ", "je_aktivni")
    search_fields = ("kod", "nazev")


admin.site.register(VekovaKategorie)


@admin.register(Zavod)
class ZavodAdmin(admin.ModelAdmin):
    list_display = ("nazev", "klub", "zacatek", "konec", "misto", "je_verejny")
    list_filter = ("je_verejny", "klub")
    search_fields = ("nazev", "misto", "klub__nazev")


admin.site.register(DisciplinyZavodu)
admin.site.register(CastZavodu)
admin.site.register(Stafeta)
admin.site.register(ClenStafety)
admin.site.register(Registrace)
admin.site.register(Vysledek)
admin.site.register(Trenink)
admin.site.register(OdpovedUcastiTreninku)
admin.site.register(Dochazka)
