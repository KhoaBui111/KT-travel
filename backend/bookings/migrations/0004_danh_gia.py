"""Bảng danh_gia - cùng cách với 0001-0003:
PostgreSQL dùng đúng SQL của schema.sql + IF NOT EXISTS (csdl-baocao đã có bảng thì giữ nguyên)."""

import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models

SQL_TAO_BANG = """
CREATE TABLE IF NOT EXISTS danh_gia (
    ma_dg           INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    so_sao          SMALLINT    NOT NULL CHECK (so_sao BETWEEN 1 AND 5),
    noi_dung        TEXT,
    ngay_danh_gia   TIMESTAMPTZ NOT NULL DEFAULT now(),
    ma_don          INTEGER     NOT NULL UNIQUE
                    REFERENCES don_dat_tour (ma_don) ON DELETE CASCADE
);
"""


def tao_bang(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(SQL_TAO_BANG)
    else:
        schema_editor.create_model(apps.get_model("bookings", "DanhGia"))


class Migration(migrations.Migration):

    dependencies = [
        ("bookings", "0003_thanh_toan"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(state_operations=[
            migrations.CreateModel(
                name="DanhGia",
                fields=[
                    ("ma_dg", models.AutoField(primary_key=True, serialize=False)),
                    ("so_sao", models.SmallIntegerField()),
                    ("noi_dung", models.TextField(blank=True, null=True)),
                    ("ngay_danh_gia", models.DateTimeField(default=django.utils.timezone.now)),
                    ("don", models.OneToOneField(
                        db_column="ma_don", on_delete=django.db.models.deletion.CASCADE,
                        related_name="danh_gia", to="bookings.dondattour")),
                ],
                options={"db_table": "danh_gia", "ordering": ["-ngay_danh_gia"]},
            ),
        ]),
        migrations.RunPython(tao_bang, migrations.RunPython.noop),
    ]
