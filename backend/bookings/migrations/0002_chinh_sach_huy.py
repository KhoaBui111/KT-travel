"""Bảng chinh_sach_huy (phí huỷ tour) - cùng cách với 0001:
PostgreSQL dùng đúng SQL của schema.sql + IF NOT EXISTS; dữ liệu mẫu chỉ thêm khi bảng trống.
"""

from django.db import migrations, models


SQL_TAO_BANG = """
CREATE TABLE IF NOT EXISTS chinh_sach_huy (
    ma_cs       INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    loai_ngay   VARCHAR(20)  NOT NULL CHECK (loai_ngay IN ('THUONG', 'LE_TET')),
    so_ngay_tu  SMALLINT     NOT NULL CHECK (so_ngay_tu >= 0),
    so_ngay_den SMALLINT,
    ty_le_phi   NUMERIC(5,2) NOT NULL CHECK (ty_le_phi BETWEEN 0 AND 100),
    CHECK (so_ngay_den IS NULL OR so_ngay_den >= so_ngay_tu)
);
"""

CHINH_SACH = [  # (loai_ngay, so_ngay_tu, so_ngay_den, ty_le_phi)
    ("THUONG", 15, None, 0),
    ("THUONG", 8, 14, 30),
    ("THUONG", 3, 7, 50),
    ("THUONG", 0, 2, 100),
    ("LE_TET", 30, None, 20),
    ("LE_TET", 15, 29, 50),
    ("LE_TET", 0, 14, 100),
]


def tao_bang(apps, schema_editor):
    ChinhSachHuy = apps.get_model("bookings", "ChinhSachHuy")
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(SQL_TAO_BANG)
    else:
        schema_editor.create_model(ChinhSachHuy)
    if not ChinhSachHuy.objects.exists():
        for loai, tu, den, tl in CHINH_SACH:
            ChinhSachHuy.objects.create(loai_ngay=loai, so_ngay_tu=tu, so_ngay_den=den, ty_le_phi=tl)


class Migration(migrations.Migration):

    dependencies = [
        ("bookings", "0001_dung_bang_dat_tour"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(state_operations=[
        migrations.CreateModel(
            name="ChinhSachHuy",
            fields=[
                ("ma_cs", models.AutoField(primary_key=True, serialize=False)),
                ("loai_ngay", models.CharField(max_length=20)),
                ("so_ngay_tu", models.SmallIntegerField()),
                ("so_ngay_den", models.SmallIntegerField(blank=True, null=True)),
                ("ty_le_phi", models.DecimalField(decimal_places=2, max_digits=5)),
            ],
            options={
                "db_table": "chinh_sach_huy",
                "ordering": ["loai_ngay", "-so_ngay_tu"],
            },
        ),
            ]),
        migrations.RunPython(tao_bang, migrations.RunPython.noop),
    ]
