import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def dedupe_profiles(apps, _schema_editor):
    Profile = apps.get_model("store", "Profile")
    seen = set()
    for profile in Profile.objects.order_by("pk"):
        if profile.user_id in seen:
            profile.delete()
        else:
            seen.add(profile.user_id)


class Migration(migrations.Migration):
    dependencies = [
        ("store", "0013_seed_more_products"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(dedupe_profiles, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="profile",
            name="user",
            field=models.OneToOneField(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="profile",
                to=settings.AUTH_USER_MODEL,
                verbose_name="Foydalanuvchi",
            ),
        ),
        migrations.AlterField(
            model_name="profile",
            name="activation_code",
            field=models.CharField(
                blank=True, max_length=128, verbose_name="Tasdiqlash kodi"
            ),
        ),
        migrations.AddField(
            model_name="profile",
            name="code_purpose",
            field=models.CharField(
                blank=True,
                choices=[
                    ("register", "Ro‘yxatdan o‘tish"),
                    ("email_change", "Email almashtirish"),
                    ("password_reset", "Parolni tiklash"),
                ],
                max_length=32,
                verbose_name="Kod maqsadi",
            ),
        ),
    ]
