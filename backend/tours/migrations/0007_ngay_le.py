"""Bảng ngay_le (ngày lễ, Tết) + gắn loại ngày cho các lịch khởi hành đang mở.

- PostgreSQL: bảng đã có sẵn trong schema.sql -> CREATE TABLE IF NOT EXISTS (không đổi gì).
  SQLite (chạy test / máy cá nhân): tạo bảng theo model.
- Bảng còn trống thì thêm sẵn các ngày lễ năm 2027.
- Lịch khởi hành MO_BAN, CHƯA có khách đặt, mà khoảng [ngày đi, ngày về] chạm ngày lễ
  -> loai_ngay = 'LE_TET' (đợt đã có khách giữ nguyên để không đổi chính sách huỷ của họ).
SQL tương đương phần cập nhật:
    UPDATE lich_khoi_hanh l SET loai_ngay = 'LE_TET'
    WHERE l.trang_thai = 'MO_BAN' AND l.so_cho_da_dat = 0
      AND EXISTS (SELECT 1 FROM ngay_le n WHERE n.ngay BETWEEN l.ngay_khoi_hanh AND l.ngay_ket_thuc);
"""

from datetime import date

from django.db import migrations, models

SQL_TAO_BANG = """
CREATE TABLE IF NOT EXISTS ngay_le (
    ma_ngay_le  INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ngay        DATE         NOT NULL UNIQUE,
    ten_ngay_le VARCHAR(100) NOT NULL
);
"""

NGAY_LE_2027 = [
    (date(2027, 1, 1), "Tết Dương lịch"),
    (date(2027, 2, 5), "Tết Nguyên đán"),
    (date(2027, 2, 6), "Tết Nguyên đán"),
    (date(2027, 2, 7), "Tết Nguyên đán"),
    (date(2027, 2, 8), "Tết Nguyên đán"),
    (date(2027, 2, 9), "Tết Nguyên đán"),
    (date(2027, 4, 30), "Ngày Giải phóng miền Nam"),
    (date(2027, 5, 1), "Quốc tế Lao động"),
    (date(2027, 9, 2), "Quốc khánh"),
]


def tao_bang(apps, schema_editor):
    NgayLe = apps.get_model("tours", "NgayLe")
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(SQL_TAO_BANG)
    else:
        schema_editor.create_model(NgayLe)
    if not NgayLe.objects.exists():
        for ngay, ten in NGAY_LE_2027:
            NgayLe.objects.create(ngay=ngay, ten_ngay_le=ten)


def gan_loai_ngay(apps, schema_editor):
    NgayLe = apps.get_model("tours", "NgayLe")
    LichKhoiHanh = apps.get_model("tours", "LichKhoiHanh")
    for lkh in LichKhoiHanh.objects.filter(trang_thai="MO_BAN", so_cho_da_dat=0):
        co_le = NgayLe.objects.filter(
            ngay__gte=lkh.ngay_khoi_hanh, ngay__lte=lkh.ngay_ket_thuc
        ).exists()
        moi = "LE_TET" if co_le else "THUONG"
        if lkh.loai_ngay != moi:
            lkh.loai_ngay = moi
            lkh.save(update_fields=["loai_ngay"])


class Migration(migrations.Migration):
    dependencies = [
        ("tours", "0006_tour_quoc_gia"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(state_operations=[
            migrations.CreateModel(
                name="NgayLe",
                fields=[
                    ("ma_ngay_le", models.AutoField(primary_key=True, serialize=False)),
                    ("ngay", models.DateField(unique=True)),
                    ("ten_ngay_le", models.CharField(max_length=100)),
                ],
                options={"db_table": "ngay_le", "ordering": ["ngay"]},
            ),
        ]),
        migrations.RunPython(tao_bang, migrations.RunPython.noop),
        migrations.RunPython(gan_loai_ngay, migrations.RunPython.noop),
    ]
