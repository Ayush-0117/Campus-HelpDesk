from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0005_campusenrollment")]

    operations = [
        migrations.AddConstraint(
            model_name="campusenrollment",
            constraint=models.UniqueConstraint(fields=("campus_id",), name="unique_campus_id"),
        ),
        migrations.RemoveConstraint(model_name="campusenrollment", name="unique_campus_id_per_role"),
        migrations.AddField(
            model_name="campusenrollment",
            name="roster_verified",
            field=models.BooleanField(default=False, editable=False),
        ),
        migrations.AlterModelOptions(
            name="campusenrollment",
            options={"verbose_name": "campus roster entry", "verbose_name_plural": "campus roster"},
        ),
    ]
