"""Thêm 3 cột phục vụ giao diện web vào bảng `tour`:
diem_noi_bat (điểm nổi bật), thu_vien_anh (nhiều ảnh), ngay_tao (ngày tạo).
"""

import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("tours", "0003_dung_bang_tour_va_lich_khoi_hanh"),
    ]

    operations = [
        migrations.AddField(
            model_name="tour",
            name="diem_noi_bat",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name="tour",
            name="thu_vien_anh",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name="tour",
            name="ngay_tao",
            field=models.DateTimeField(auto_now_add=True, default=django.utils.timezone.now),
            preserve_default=False,
        ),
        migrations.AlterModelOptions(
            name="tour",
            options={"ordering": ["-ngay_tao", "-ma_tour"]},
        ),
    ]
