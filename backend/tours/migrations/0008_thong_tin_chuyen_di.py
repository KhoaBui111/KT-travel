"""Thông tin chuyến đi cho khách.

- tour: thêm bao_gom, khong_bao_gom, can_mang_theo, luu_y.
- lich_trinh: bảng ĐÃ CÓ SẴN trong schema.sql (PostgreSQL) -> chỉ thêm cột bua_an.
  SQLite (test / máy cá nhân): tạo bảng theo model.
- nhan_vien, phan_cong: bảng mới (ai đi chuyến nào, vai trò gì).
"""

import django.db.models.deletion
from django.db import migrations, models

SQL_LICH_TRINH = """
CREATE TABLE IF NOT EXISTS lich_trinh (
    ma_lich_trinh INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ngay_thu      SMALLINT     NOT NULL CHECK (ngay_thu >= 1),
    tieu_de       VARCHAR(200) NOT NULL,
    noi_dung      TEXT,
    ma_tour       INTEGER      NOT NULL REFERENCES tour(ma_tour) ON DELETE CASCADE,
    UNIQUE (ma_tour, ngay_thu)
);
ALTER TABLE lich_trinh ADD COLUMN IF NOT EXISTS bua_an VARCHAR(50);
"""


def dung_bang_lich_trinh(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(SQL_LICH_TRINH)
    else:
        schema_editor.create_model(apps.get_model("tours", "LichTrinh"))


class Migration(migrations.Migration):

    dependencies = [
        ("tours", "0007_ngay_le"),
    ]

    operations = [
        migrations.CreateModel(
            name="NhanVien",
            fields=[
                ("ma_nv", models.AutoField(primary_key=True, serialize=False)),
                ("ten_nv", models.CharField(max_length=100)),
                ("so_dien_thoai", models.CharField(max_length=15)),
                (
                    "trang_thai",
                    models.CharField(
                        choices=[("DANG_LAM", "Đang làm"), ("NGHI_VIEC", "Nghỉ việc")],
                        default="DANG_LAM",
                        max_length=20,
                    ),
                ),
            ],
            options={
                "db_table": "nhan_vien",
                "ordering": ["ten_nv"],
            },
        ),
        migrations.AddField(
            model_name="tour",
            name="bao_gom",
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="tour",
            name="can_mang_theo",
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="tour",
            name="khong_bao_gom",
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="tour",
            name="luu_y",
            field=models.TextField(blank=True, null=True),
        ),
        migrations.SeparateDatabaseAndState(state_operations=[
                migrations.CreateModel(
                    name="LichTrinh",
                    fields=[
                        ("ma_lich_trinh", models.AutoField(primary_key=True, serialize=False)),
                        ("ngay_thu", models.SmallIntegerField()),
                        ("tieu_de", models.CharField(max_length=200)),
                        ("noi_dung", models.TextField(blank=True, null=True)),
                        ("bua_an", models.CharField(blank=True, max_length=50, null=True)),
                        (
                            "tour",
                            models.ForeignKey(
                                db_column="ma_tour",
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="lich_trinh",
                                to="tours.tour",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "lich_trinh",
                        "ordering": ["tour", "ngay_thu"],
                        "constraints": [
                            models.UniqueConstraint(
                                fields=("tour", "ngay_thu"), name="lich_trinh_ma_tour_ngay_thu_key"
                            ),
                            models.CheckConstraint(
                                condition=models.Q(("ngay_thu__gte", 1)),
                                name="lich_trinh_ngay_thu_check",
                            ),
                        ],
                    },
                ),
        ]),
        migrations.RunPython(dung_bang_lich_trinh, migrations.RunPython.noop),
        migrations.CreateModel(
            name="PhanCong",
            fields=[
                ("ma_phan_cong", models.AutoField(primary_key=True, serialize=False)),
                (
                    "vai_tro",
                    models.CharField(
                        choices=[
                            ("HUONG_DAN_VIEN", "Hướng dẫn viên"),
                            ("GIAM_SAT", "Giám sát tour"),
                            ("DIEU_HANH", "Trực điều hành"),
                        ],
                        max_length=20,
                    ),
                ),
                (
                    "lich_khoi_hanh",
                    models.ForeignKey(
                        db_column="ma_lkh",
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="phan_cong",
                        to="tours.lichkhoihanh",
                    ),
                ),
                (
                    "nhan_vien",
                    models.ForeignKey(
                        db_column="ma_nv",
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="phan_cong",
                        to="tours.nhanvien",
                    ),
                ),
            ],
            options={
                "db_table": "phan_cong",
                "ordering": ["lich_khoi_hanh", "vai_tro"],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("lich_khoi_hanh", "nhan_vien"),
                        name="phan_cong_mot_nv_mot_vai_tro",
                    )
                ],
            },
        ),
    ]
