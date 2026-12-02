from django.db import migrations, models
import django.db.models.deletion


OPEN_AGE_CATEGORY = {
    "kod": "bez-vekoveho-omezeni",
    "nazev": "Bez věkového omezení",
}


def assign_open_age_category(apps, schema_editor):
    VekovaKategorie = apps.get_model("zavody", "VekovaKategorie")
    DisciplinyZavodu = apps.get_model("zavody", "DisciplinyZavodu")
    database = schema_editor.connection.alias

    category, _ = VekovaKategorie.objects.using(database).get_or_create(
        kod=OPEN_AGE_CATEGORY["kod"],
        defaults={"nazev": OPEN_AGE_CATEGORY["nazev"]},
    )
    DisciplinyZavodu.objects.using(database).filter(
        vekova_kategorie__isnull=True
    ).update(vekova_kategorie_id=category.pk)


class Migration(migrations.Migration):

    dependencies = [
        ("zavody", "0001_initial_private_club_model"),
    ]

    operations = [
        migrations.RunPython(
            assign_open_age_category,
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="disciplinyzavodu",
            name="vekova_kategorie",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="discipliny_zavodu",
                to="zavody.vekovakategorie",
            ),
        ),
        migrations.AddConstraint(
            model_name="disciplinyzavodu",
            constraint=models.UniqueConstraint(
                fields=(
                    "zavod",
                    "disciplina",
                    "vekova_kategorie",
                    "kategorie_pohlavi",
                ),
                name="uniq_disc_zavodu_kategorie",
            ),
        ),
    ]
