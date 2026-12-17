from django.db import migrations


DISCIPLINES = (
    ("volny_zpusob", 50, "50 m volný způsob", "volny-zpusob-50"),
    ("volny_zpusob", 100, "100 m volný způsob", "volny-zpusob-100"),
    ("volny_zpusob", 200, "200 m volný způsob", "volny-zpusob-200"),
    ("volny_zpusob", 400, "400 m volný způsob", "volny-zpusob-400"),
    ("volny_zpusob", 800, "800 m volný způsob", "volny-zpusob-800"),
    ("volny_zpusob", 1500, "1500 m volný způsob", "volny-zpusob-1500"),
    ("znak", 50, "50 m znak", "znak-50"),
    ("znak", 100, "100 m znak", "znak-100"),
    ("znak", 200, "200 m znak", "znak-200"),
    ("prsa", 50, "50 m prsa", "prsa-50"),
    ("prsa", 100, "100 m prsa", "prsa-100"),
    ("prsa", 200, "200 m prsa", "prsa-200"),
    ("motylek", 50, "50 m motýlek", "motylek-50"),
    ("motylek", 100, "100 m motýlek", "motylek-100"),
    ("motylek", 200, "200 m motýlek", "motylek-200"),
    ("polohovy_zavod", 200, "200 m polohový závod", "polohovy-zavod-200"),
    ("polohovy_zavod", 400, "400 m polohový závod", "polohovy-zavod-400"),
)


AGE_CATEGORIES = (
    ("mladsi-zactvo-10", "Mladší žactvo (10 let)", 10, 10),
    ("mladsi-zactvo-11-12", "Mladší žactvo (11–12 let)", 11, 12),
    ("starsi-zactvo-13-14", "Starší žactvo (13–14 let)", 13, 14),
    ("mladsi-juniori-15-16", "Mladší junioři (15–16 let)", 15, 16),
    ("starsi-juniori-17-18", "Starší junioři (17–18 let)", 17, 18),
    ("dospeli-19-plus", "Dospělí / open (19+, bez horní hranice)", 19, None),
    ("masters-25-29", "Masters (25–29 let)", 25, 29),
    ("masters-30-34", "Masters (30–34 let)", 30, 34),
    ("masters-35-39", "Masters (35–39 let)", 35, 39),
    ("masters-40-44", "Masters (40–44 let)", 40, 44),
    ("masters-45-49", "Masters (45–49 let)", 45, 49),
    ("masters-50-54", "Masters (50–54 let)", 50, 54),
    ("masters-55-59", "Masters (55–59 let)", 55, 59),
    ("masters-60-64", "Masters (60–64 let)", 60, 64),
    ("masters-65-69", "Masters (65–69 let)", 65, 69),
    ("masters-70-74", "Masters (70–74 let)", 70, 74),
    ("masters-75-79", "Masters (75–79 let)", 75, 79),
    ("masters-80-84", "Masters (80–84 let)", 80, 84),
    ("masters-85-89", "Masters (85–89 let)", 85, 89),
    ("masters-90-94", "Masters (90–94 let)", 90, 94),
    ("masters-95-99", "Masters (95–99 let)", 95, 99),
    ("masters-100-plus", "Masters (100+ let)", 100, None),
)


def seed_swimming_catalog(apps, schema_editor):
    Disciplina = apps.get_model("zavody", "Disciplina")
    VekovaKategorie = apps.get_model("zavody", "VekovaKategorie")
    database = schema_editor.connection.alias

    for style, distance, name, code in DISCIPLINES:
        Disciplina.objects.using(database).get_or_create(
            styl=style,
            delka_m=distance,
            typ="individualni",
            defaults={
                "kod": code,
                "nazev": name,
                "je_aktivni": True,
            },
        )

    for code, name, minimum_age, maximum_age in AGE_CATEGORIES:
        VekovaKategorie.objects.using(database).get_or_create(
            kod=code,
            defaults={
                "nazev": name,
                "minimalni_vek": minimum_age,
                "maximalni_vek": maximum_age,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("zavody", "0003_odpoveducastitreninku"),
    ]

    operations = [
        migrations.RunPython(seed_swimming_catalog, migrations.RunPython.noop),
    ]
