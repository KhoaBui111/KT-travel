"""Thêm cột quoc_gia (quốc gia) cho bảng `tour` để phân biệt tour trong nước / nước ngoài.

SQL tương đương trên PostgreSQL:
    ALTER TABLE tour ADD COLUMN quoc_gia VARCHAR(100) NOT NULL DEFAULT 'Việt Nam';
    UPDATE tour SET quoc_gia = diem_den WHERE diem_den IN ('Nhật Bản', 'Hàn Quốc', ...);
Tour cũ mặc định là "Việt Nam"; tour nào có điểm đến là tên một nước thì lấy luôn tên nước đó.
"""

from django.db import migrations, models

TEN_NUOC = [
    "Nhật Bản", "Hàn Quốc", "Trung Quốc", "Đài Loan", "Hồng Kông", "Thái Lan", "Singapore",
    "Malaysia", "Indonesia", "Campuchia", "Lào", "Philippines", "Ấn Độ", "Dubai", "Úc",
    "Pháp", "Đức", "Ý", "Thụy Sĩ", "Tây Ban Nha", "Bồ Đào Nha", "Anh", "Hà Lan", "Bỉ",
    "Nga", "Mỹ", "Canada", "Thổ Nhĩ Kỳ",
]


def gan_quoc_gia(apps, schema_editor):
    Tour = apps.get_model("tours", "Tour")
    for ten in TEN_NUOC:
        Tour.objects.filter(diem_den__iexact=ten).update(quoc_gia=ten)


class Migration(migrations.Migration):
    dependencies = [
        ("tours", "0005_chep_du_lieu_tour_cu"),
    ]

    operations = [
        migrations.AddField(
            model_name="tour",
            name="quoc_gia",
            field=models.CharField(default="Việt Nam", max_length=100),
        ),
        migrations.RunPython(gan_quoc_gia, migrations.RunPython.noop),
    ]
