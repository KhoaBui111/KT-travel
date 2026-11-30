"""Chuyển model Tour sang 2 bảng trong thiết kế: `tour` và `lich_khoi_hanh`.

- Bảng cũ `tours_tour` KHÔNG bị xoá (chỉ bỏ khỏi code) để còn chép dữ liệu ở 0005.
- PostgreSQL: tạo bảng bằng đúng câu lệnh trong schema.sql, có IF NOT EXISTS
  -> nhánh csdl-baocao (đã có bảng) không bị ảnh hưởng, nhánh production thì được tạo mới.
- SQLite (chạy test): để Django tự tạo bảng theo model.
"""

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import F, Q

SQL_TAO_BANG = """
CREATE TABLE IF NOT EXISTS tour (
    ma_tour             INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten_tour            VARCHAR(200) NOT NULL,
    diem_khoi_hanh      VARCHAR(100) NOT NULL,
    diem_den            VARCHAR(100) NOT NULL,
    so_ngay             SMALLINT     NOT NULL CHECK (so_ngay >= 1),
    so_dem              SMALLINT     NOT NULL CHECK (so_dem >= 0),
    phuong_tien         VARCHAR(100),
    mo_ta               TEXT,
    hinh_anh            TEXT,
    gia_co_ban          NUMERIC(14,0) NOT NULL CHECK (gia_co_ban >= 0),
    phu_thu_phong_don   NUMERIC(14,0) NOT NULL DEFAULT 0 CHECK (phu_thu_phong_don >= 0),
    trang_thai          VARCHAR(20)  NOT NULL DEFAULT 'DANG_BAN'
                        CHECK (trang_thai IN ('DANG_BAN', 'NGUNG_BAN')),
    CHECK (so_dem BETWEEN so_ngay - 1 AND so_ngay)
);

CREATE TABLE IF NOT EXISTS lich_khoi_hanh (
    ma_lkh          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ngay_khoi_hanh  DATE          NOT NULL,
    ngay_ket_thuc   DATE          NOT NULL,
    gio_tap_trung   TIME,
    diem_tap_trung  VARCHAR(255),
    gia_nguoi_lon   NUMERIC(14,0) NOT NULL CHECK (gia_nguoi_lon >= 0),
    tong_so_cho     INTEGER       NOT NULL CHECK (tong_so_cho > 0),
    so_cho_da_dat   INTEGER       NOT NULL DEFAULT 0,
    loai_ngay       VARCHAR(20)   NOT NULL DEFAULT 'THUONG'
                    CHECK (loai_ngay IN ('THUONG', 'LE_TET')),
    trang_thai      VARCHAR(20)   NOT NULL DEFAULT 'MO_BAN'
                    CHECK (trang_thai IN ('MO_BAN', 'DA_DONG', 'DA_HUY')),
    ma_tour         INTEGER       NOT NULL REFERENCES tour (ma_tour) ON DELETE RESTRICT,
    CHECK (ngay_ket_thuc >= ngay_khoi_hanh),
    CHECK (so_cho_da_dat BETWEEN 0 AND tong_so_cho)
);

CREATE INDEX IF NOT EXISTS idx_lkh_tour_ngay ON lich_khoi_hanh (ma_tour, ngay_khoi_hanh);
"""


def tao_bang(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(SQL_TAO_BANG)
    else:
        schema_editor.create_model(apps.get_model("tours", "Tour"))
        schema_editor.create_model(apps.get_model("tours", "LichKhoiHanh"))


class Migration(migrations.Migration):
    dependencies = [
        ("tours", "0002_tour_details"),
    ]

    operations = [
        # 1) Bỏ model cũ khỏi code, GIỮ NGUYÊN bảng tours_tour trong CSDL
        migrations.SeparateDatabaseAndState(
            state_operations=[migrations.DeleteModel(name="Tour")],
        ),
        # 2) Khai báo model mới trỏ vào bảng tour / lich_khoi_hanh
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name="Tour",
                    fields=[
                        ("ma_tour", models.AutoField(primary_key=True, serialize=False)),
                        ("ten_tour", models.CharField(max_length=200)),
                        ("diem_khoi_hanh", models.CharField(max_length=100)),
                        ("diem_den", models.CharField(max_length=100)),
                        ("so_ngay", models.SmallIntegerField()),
                        ("so_dem", models.SmallIntegerField()),
                        ("phuong_tien", models.CharField(blank=True, max_length=100, null=True)),
                        ("mo_ta", models.TextField(blank=True, null=True)),
                        ("hinh_anh", models.TextField(blank=True, null=True)),
                        ("gia_co_ban", models.DecimalField(decimal_places=0, max_digits=14)),
                        (
                            "phu_thu_phong_don",
                            models.DecimalField(decimal_places=0, default=0, max_digits=14),
                        ),
                        (
                            "trang_thai",
                            models.CharField(
                                choices=[("DANG_BAN", "Đang bán"), ("NGUNG_BAN", "Ngừng bán")],
                                default="DANG_BAN",
                                max_length=20,
                            ),
                        ),
                    ],
                    options={
                        "db_table": "tour",
                        "ordering": ["-ma_tour"],
                        "constraints": [
                            models.CheckConstraint(
                                condition=Q(so_ngay__gte=1), name="tour_so_ngay_hop_le"
                            ),
                            models.CheckConstraint(
                                condition=Q(
                                    so_dem__gte=F("so_ngay") - 1, so_dem__lte=F("so_ngay")
                                ),
                                name="tour_so_dem_hop_le",
                            ),
                        ],
                    },
                ),
                migrations.CreateModel(
                    name="LichKhoiHanh",
                    fields=[
                        ("ma_lkh", models.AutoField(primary_key=True, serialize=False)),
                        ("ngay_khoi_hanh", models.DateField()),
                        ("ngay_ket_thuc", models.DateField()),
                        ("gio_tap_trung", models.TimeField(blank=True, null=True)),
                        (
                            "diem_tap_trung",
                            models.CharField(blank=True, max_length=255, null=True),
                        ),
                        ("gia_nguoi_lon", models.DecimalField(decimal_places=0, max_digits=14)),
                        ("tong_so_cho", models.IntegerField()),
                        ("so_cho_da_dat", models.IntegerField(default=0)),
                        (
                            "loai_ngay",
                            models.CharField(
                                choices=[("THUONG", "Ngày thường"), ("LE_TET", "Lễ, Tết")],
                                default="THUONG",
                                max_length=20,
                            ),
                        ),
                        (
                            "trang_thai",
                            models.CharField(
                                choices=[
                                    ("MO_BAN", "Mở bán"),
                                    ("DA_DONG", "Đã đóng"),
                                    ("DA_HUY", "Đã huỷ"),
                                ],
                                default="MO_BAN",
                                max_length=20,
                            ),
                        ),
                        (
                            "tour",
                            models.ForeignKey(
                                db_column="ma_tour",
                                on_delete=django.db.models.deletion.PROTECT,
                                related_name="lich_khoi_hanh",
                                to="tours.tour",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "lich_khoi_hanh",
                        "ordering": ["ngay_khoi_hanh"],
                        "constraints": [
                            models.CheckConstraint(
                                condition=Q(ngay_ket_thuc__gte=F("ngay_khoi_hanh")),
                                name="lkh_ngay_hop_le",
                            ),
                            models.CheckConstraint(
                                condition=Q(
                                    so_cho_da_dat__gte=0, so_cho_da_dat__lte=F("tong_so_cho")
                                ),
                                name="lkh_khong_vuot_so_cho",
                            ),
                        ],
                    },
                ),
            ],
        ),
        # 3) Tạo bảng trong CSDL (chạy sau bước 2 để Django đã biết 2 model mới)
        migrations.RunPython(tao_bang, migrations.RunPython.noop),
    ]
