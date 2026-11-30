"""Chép các tour đang có trong bảng cũ `tours_tour` sang bảng `tour`,
mỗi ngày trong cột `dates` thành 1 dòng `lich_khoi_hanh` (mặc định 30 chỗ).
Bảng cũ vẫn được giữ lại (chỉ đọc), không bị xoá.
"""

import json
import re
from datetime import date, timedelta

from django.db import migrations

SO_CHO_MAC_DINH = 30


def doc_json(value):
    if value is None:
        return []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return []
    return value if isinstance(value, list) else []


def tach_so_ngay_dem(duration):
    """'3 ngày 2 đêm' / '9ngay 8dem' / '1 ngày' -> (so_ngay, so_dem)."""
    so = [int(x) for x in re.findall(r"\d+", duration or "")]
    so_ngay = so[0] if so and so[0] >= 1 else 1
    so_dem = so[1] if len(so) > 1 else so_ngay - 1
    if not (so_ngay - 1 <= so_dem <= so_ngay):
        so_dem = so_ngay - 1
    return so_ngay, so_dem


def chep(apps, schema_editor):
    conn = schema_editor.connection
    if "tours_tour" not in conn.introspection.table_names():
        return
    Tour = apps.get_model("tours", "Tour")
    LichKhoiHanh = apps.get_model("tours", "LichKhoiHanh")

    with conn.cursor() as cur:
        cur.execute(
            "SELECT name, price, duration, departure, airline, description,"
            " highlights, dates, gallery, created_at FROM tours_tour ORDER BY id"
        )
        rows = cur.fetchall()

    for name, price, duration, departure, airline, mo_ta, highlights, dates, gallery, tao in rows:
        so_ngay, so_dem = tach_so_ngay_dem(duration)
        anh = [a for a in doc_json(gallery) if isinstance(a, str)]
        tour = Tour.objects.create(
            ten_tour=name,
            diem_khoi_hanh=departure or "Chưa cập nhật",
            diem_den=name,
            so_ngay=so_ngay,
            so_dem=so_dem,
            phuong_tien=airline or None,
            mo_ta=mo_ta or None,
            hinh_anh=anh[0] if anh and not anh[0].startswith("data:") else None,
            gia_co_ban=price,
            diem_noi_bat=[h for h in doc_json(highlights) if isinstance(h, str)],
            thu_vien_anh=anh,
        )
        if tao:  # giữ ngày tạo cũ (auto_now_add đã ghi đè khi create)
            Tour.objects.filter(pk=tour.pk).update(ngay_tao=tao)
        for d in sorted(set(doc_json(dates))):
            try:
                ngay = date.fromisoformat(d)
            except (TypeError, ValueError):
                continue
            LichKhoiHanh.objects.create(
                tour=tour,
                ngay_khoi_hanh=ngay,
                ngay_ket_thuc=ngay + timedelta(days=so_ngay - 1),
                gia_nguoi_lon=price,
                tong_so_cho=SO_CHO_MAC_DINH,
            )


class Migration(migrations.Migration):
    dependencies = [
        ("tours", "0004_them_cot_giao_dien"),
    ]

    operations = [
        migrations.RunPython(chep, migrations.RunPython.noop),
    ]
