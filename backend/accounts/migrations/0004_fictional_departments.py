from django.db import migrations


def seed_existing_demo_departments(apps, schema_editor):
    user = apps.get_model("accounts", "User")
    alias = schema_editor.connection.alias
    for name, department in (("student01", "Engineering"), ("student02", "Arts"), ("staff01", "Arts")):
        user.objects.using(alias).filter(email=f"{name}@example.com", department="").update(department=department)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_account_department")]
    operations = [migrations.RunPython(seed_existing_demo_departments, migrations.RunPython.noop)]
