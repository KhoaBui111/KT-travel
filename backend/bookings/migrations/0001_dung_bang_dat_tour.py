"""Đặt tour: 4 bảng thiết kế nhom_tuoi, tham_so, don_dat_tour, hanh_khach (+ khuyen_mai cho khoá ngoại).

- PostgreSQL: tạo bảng bằng đúng câu lệnh trong schema.sql với IF NOT EXISTS
  -> nhánh csdl-baocao (đã có bảng + dữ liệu mẫu) không bị ảnh hưởng.
- SQLite (chạy test): Django tự tạo bảng theo model.
- Dữ liệu cấu hình (3 nhóm tuổi, tham số giữ chỗ) chỉ thêm nếu CHƯA có.
"""

import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models

SQL_TAO_BANG = """
CREATE TABLE IF NOT EXISTS nhom_tuoi (
    ma_nhom     INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten_nhom    VARCHAR(50)  NOT NULL UNIQUE,
    tuoi_tu     SMALLINT     NOT NULL CHECK (tuoi_tu >= 0),
    tuoi_den    SMALLINT     NOT NULL,
    ty_le_gia   NUMERIC(5,2) NOT NULL CHECK (ty_le_gia BETWEEN 0 AND 100),
    chiem_cho   BOOLEAN      NOT NULL DEFAULT TRUE,
    CHECK (tuoi_den >= tuoi_tu)
);
CREATE TABLE IF NOT EXISTS tham_so (
    ma_tham_so  INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten_tham_so VARCHAR(50)  NOT NULL UNIQUE,
    gia_tri     VARCHAR(100) NOT NULL,
    mo_ta       VARCHAR(255)
);
CREATE TABLE IF NOT EXISTS khuyen_mai (
    ma_km           INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_code         VARCHAR(30)   NOT NULL UNIQUE,
    ten_km          VARCHAR(200)  NOT NULL,
    loai_giam       VARCHAR(20)   NOT NULL CHECK (loai_giam IN ('PHAN_TRAM', 'SO_TIEN')),
    gia_tri_giam    NUMERIC(14,2) NOT NULL CHECK (gia_tri_giam > 0),
    giam_toi_da     NUMERIC(14,0) CHECK (giam_toi_da > 0),
    don_toi_thieu   NUMERIC(14,0) NOT NULL DEFAULT 0 CHECK (don_toi_thieu >= 0),
    ngay_bat_dau    TIMESTAMPTZ   NOT NULL,
    ngay_ket_thuc   TIMESTAMPTZ   NOT NULL,
    so_luot_toi_da  INTEGER       CHECK (so_luot_toi_da > 0),
    so_luot_da_dung INTEGER       NOT NULL DEFAULT 0 CHECK (so_luot_da_dung >= 0),
    trang_thai      VARCHAR(20)   NOT NULL DEFAULT 'HOAT_DONG'
                    CHECK (trang_thai IN ('HOAT_DONG', 'TAM_NGUNG')),
    CHECK (ngay_ket_thuc > ngay_bat_dau),
    CHECK (loai_giam <> 'PHAN_TRAM' OR gia_tri_giam <= 100),
    CHECK (so_luot_toi_da IS NULL OR so_luot_da_dung <= so_luot_toi_da)
);
CREATE TABLE IF NOT EXISTS don_dat_tour (
    ma_don          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ho_ten_lien_he  VARCHAR(100)  NOT NULL,
    sdt_lien_he     VARCHAR(15)   NOT NULL,
    email_lien_he   VARCHAR(254)  NOT NULL,
    so_nguoi_lon    SMALLINT      NOT NULL CHECK (so_nguoi_lon >= 1),
    so_tre_em       SMALLINT      NOT NULL DEFAULT 0 CHECK (so_tre_em >= 0),
    so_em_be        SMALLINT      NOT NULL DEFAULT 0 CHECK (so_em_be >= 0),
    so_phong_don    SMALLINT      NOT NULL DEFAULT 0 CHECK (so_phong_don >= 0),
    phu_thu         NUMERIC(14,0) NOT NULL DEFAULT 0 CHECK (phu_thu >= 0),
    tong_tien       NUMERIC(14,0) NOT NULL CHECK (tong_tien >= 0),
    trang_thai      VARCHAR(20)   NOT NULL DEFAULT 'CHO_THANH_TOAN'
                    CHECK (trang_thai IN ('CHO_THANH_TOAN', 'DA_XAC_NHAN', 'HOAN_THANH', 'DA_HUY')),
    ngay_dat        TIMESTAMPTZ   NOT NULL DEFAULT now(),
    han_giu_cho     TIMESTAMPTZ   NOT NULL,
    phuong_thuc_tt  VARCHAR(20)   NOT NULL
                    CHECK (phuong_thuc_tt IN ('VNPAY', 'CHUYEN_KHOAN', 'VAN_PHONG')),
    so_tien_giam    NUMERIC(14,0) NOT NULL DEFAULT 0 CHECK (so_tien_giam >= 0),
    ghi_chu         TEXT,
    ngay_huy        TIMESTAMPTZ,
    ly_do_huy       TEXT,
    phi_huy         NUMERIC(14,0) CHECK (phi_huy >= 0),
    so_tien_hoan    NUMERIC(14,0) CHECK (so_tien_hoan >= 0),
    ma_tk           INTEGER NOT NULL REFERENCES tai_khoan (ma_tk) ON DELETE RESTRICT,
    ma_lkh          INTEGER NOT NULL REFERENCES lich_khoi_hanh (ma_lkh) ON DELETE RESTRICT,
    ma_km           INTEGER          REFERENCES khuyen_mai (ma_km) ON DELETE RESTRICT,
    CHECK (han_giu_cho > ngay_dat),
    CHECK ((trang_thai = 'DA_HUY') = (ngay_huy IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS hanh_khach (
    ma_hk           INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ho_ten          VARCHAR(100)  NOT NULL,
    ngay_sinh       DATE          NOT NULL,
    gioi_tinh       VARCHAR(10)   CHECK (gioi_tinh IN ('NAM', 'NU', 'KHAC')),
    so_dien_thoai   VARCHAR(15),
    don_gia         NUMERIC(14,0) NOT NULL CHECK (don_gia >= 0),
    ma_don          INTEGER NOT NULL REFERENCES don_dat_tour (ma_don) ON DELETE CASCADE,
    ma_nhom         INTEGER NOT NULL REFERENCES nhom_tuoi (ma_nhom) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_don_tai_khoan ON don_dat_tour (ma_tk);
CREATE INDEX IF NOT EXISTS idx_don_lkh ON don_dat_tour (ma_lkh);
CREATE INDEX IF NOT EXISTS idx_hk_don ON hanh_khach (ma_don);
"""

NHOM_TUOI = [  # (ten, tuoi_tu, tuoi_den, ty_le_gia, chiem_cho)
    ("Người lớn", 12, 120, 100, True),
    ("Trẻ em", 2, 11, 75, True),
    ("Em bé", 0, 1, 0, False),
]
THAM_SO = [
    ("GIU_CHO_VNPAY_PHUT", "30", "Thời hạn giữ chỗ khi thanh toán VNPay (phút)"),
    ("GIU_CHO_CHUYEN_KHOAN_GIO", "24", "Thời hạn giữ chỗ khi chuyển khoản (giờ)"),
    ("GIU_CHO_VAN_PHONG_GIO", "48", "Thời hạn giữ chỗ khi trả tại văn phòng (giờ)"),
]


def tao_bang(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(SQL_TAO_BANG)
    else:
        for ten in ("NhomTuoi", "ThamSo", "DonDatTour", "HanhKhach"):
            schema_editor.create_model(apps.get_model("bookings", ten))
    NhomTuoi = apps.get_model("bookings", "NhomTuoi")
    ThamSo = apps.get_model("bookings", "ThamSo")
    if not NhomTuoi.objects.exists():
        for ten, tu, den, tl, cho in NHOM_TUOI:
            NhomTuoi.objects.create(
                ten_nhom=ten, tuoi_tu=tu, tuoi_den=den, ty_le_gia=tl, chiem_cho=cho
            )
    for ten, gia_tri, mo_ta in THAM_SO:
        ThamSo.objects.get_or_create(ten_tham_so=ten, defaults={"gia_tri": gia_tri, "mo_ta": mo_ta})


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("accounts", "0001_initial"),
        ("tours", "0005_chep_du_lieu_tour_cu"),
    ]

    operations = [
        # Khai báo model (chỉ trạng thái); bảng được tạo ở bước tao_bang bên dưới
        migrations.SeparateDatabaseAndState(state_operations=[
        migrations.CreateModel(
            name="NhomTuoi",
            fields=[
                ("ma_nhom", models.AutoField(primary_key=True, serialize=False)),
                ("ten_nhom", models.CharField(max_length=50, unique=True)),
                ("tuoi_tu", models.SmallIntegerField()),
                ("tuoi_den", models.SmallIntegerField()),
                ("ty_le_gia", models.DecimalField(decimal_places=2, max_digits=5)),
                ("chiem_cho", models.BooleanField(default=True)),
            ],
            options={
                "db_table": "nhom_tuoi",
                "ordering": ["-tuoi_tu"],
            },
        ),
        migrations.CreateModel(
            name="ThamSo",
            fields=[
                ("ma_tham_so", models.AutoField(primary_key=True, serialize=False)),
                ("ten_tham_so", models.CharField(max_length=50, unique=True)),
                ("gia_tri", models.CharField(max_length=100)),
                ("mo_ta", models.CharField(blank=True, max_length=255, null=True)),
            ],
            options={
                "db_table": "tham_so",
            },
        ),
        migrations.CreateModel(
            name="DonDatTour",
            fields=[
                ("ma_don", models.AutoField(primary_key=True, serialize=False)),
                ("ho_ten_lien_he", models.CharField(max_length=100)),
                ("sdt_lien_he", models.CharField(max_length=15)),
                ("email_lien_he", models.EmailField(max_length=254)),
                ("so_nguoi_lon", models.SmallIntegerField()),
                ("so_tre_em", models.SmallIntegerField(default=0)),
                ("so_em_be", models.SmallIntegerField(default=0)),
                ("so_phong_don", models.SmallIntegerField(default=0)),
                (
                    "phu_thu",
                    models.DecimalField(decimal_places=0, default=0, max_digits=14),
                ),
                ("tong_tien", models.DecimalField(decimal_places=0, max_digits=14)),
                (
                    "trang_thai",
                    models.CharField(
                        choices=[
                            ("CHO_THANH_TOAN", "Chờ thanh toán"),
                            ("DA_XAC_NHAN", "Đã xác nhận"),
                            ("HOAN_THANH", "Hoàn thành"),
                            ("DA_HUY", "Đã huỷ"),
                        ],
                        default="CHO_THANH_TOAN",
                        max_length=20,
                    ),
                ),
                ("ngay_dat", models.DateTimeField(default=django.utils.timezone.now)),
                ("han_giu_cho", models.DateTimeField()),
                (
                    "phuong_thuc_tt",
                    models.CharField(
                        choices=[
                            ("VNPAY", "VNPay"),
                            ("CHUYEN_KHOAN", "Chuyển khoản"),
                            ("VAN_PHONG", "Thanh toán tại văn phòng"),
                        ],
                        max_length=20,
                    ),
                ),
                (
                    "so_tien_giam",
                    models.DecimalField(decimal_places=0, default=0, max_digits=14),
                ),
                ("ghi_chu", models.TextField(blank=True, null=True)),
                ("ngay_huy", models.DateTimeField(blank=True, null=True)),
                ("ly_do_huy", models.TextField(blank=True, null=True)),
                (
                    "phi_huy",
                    models.DecimalField(
                        blank=True, decimal_places=0, max_digits=14, null=True
                    ),
                ),
                (
                    "so_tien_hoan",
                    models.DecimalField(
                        blank=True, decimal_places=0, max_digits=14, null=True
                    ),
                ),
                ("ma_km", models.IntegerField(blank=True, null=True)),
                (
                    "lich_khoi_hanh",
                    models.ForeignKey(
                        db_column="ma_lkh",
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="don_dat",
                        to="tours.lichkhoihanh",
                    ),
                ),
                (
                    "tai_khoan",
                    models.ForeignKey(
                        db_column="ma_tk",
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="don_dat",
                        to="accounts.taikhoan",
                    ),
                ),
            ],
            options={
                "db_table": "don_dat_tour",
                "ordering": ["-ngay_dat"],
            },
        ),
        migrations.CreateModel(
            name="HanhKhach",
            fields=[
                ("ma_hk", models.AutoField(primary_key=True, serialize=False)),
                ("ho_ten", models.CharField(max_length=100)),
                ("ngay_sinh", models.DateField()),
                (
                    "gioi_tinh",
                    models.CharField(
                        blank=True,
                        choices=[("NAM", "Nam"), ("NU", "Nữ"), ("KHAC", "Khác")],
                        max_length=10,
                        null=True,
                    ),
                ),
                (
                    "so_dien_thoai",
                    models.CharField(blank=True, max_length=15, null=True),
                ),
                ("don_gia", models.DecimalField(decimal_places=0, max_digits=14)),
                (
                    "don",
                    models.ForeignKey(
                        db_column="ma_don",
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="hanh_khach",
                        to="bookings.dondattour",
                    ),
                ),
                (
                    "nhom",
                    models.ForeignKey(
                        db_column="ma_nhom",
                        on_delete=django.db.models.deletion.PROTECT,
                        to="bookings.nhomtuoi",
                    ),
                ),
            ],
            options={
                "db_table": "hanh_khach",
                "ordering": ["ma_hk"],
            },
        ),
            ]),
        migrations.RunPython(tao_bang, migrations.RunPython.noop),
    ]
