import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("tours", "0008_thong_tin_chuyen_di"),
    ]

    operations = [
        migrations.CreateModel(
            name="TourYeuThich",
            fields=[
                ("ma_tour_yeu_thich", models.AutoField(primary_key=True, serialize=False)),
                ("ngay_tao", models.DateTimeField(auto_now_add=True)),
                ("tai_khoan", models.ForeignKey(db_column="ma_tk",
                    on_delete=django.db.models.deletion.CASCADE, related_name="tour_yeu_thich",
                    to=settings.AUTH_USER_MODEL)),
                ("tour", models.ForeignKey(db_column="ma_tour",
                    on_delete=django.db.models.deletion.CASCADE, related_name="yeu_thich_boi",
                    to="tours.tour")),
            ],
            options={
                "db_table": "tour_yeu_thich",
                "constraints": [models.UniqueConstraint(fields=("tai_khoan", "tour"),
                    name="tour_yeu_thich_tk_tour_uniq")],
            },
        ),
    ]
