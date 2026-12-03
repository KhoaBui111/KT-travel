"""Bảng hoan_tien + 2 tham số mới.

- hoan_tien: ghi nhận trả lại tiền cho đơn đã huỷ (CHO_HOAN -> DA_HOAN).
  Đơn ĐÃ HUỶ từ trước mà có so_tien_hoan > 0 -> tạo sẵn 1 dòng CHO_HOAN để admin xử lý tiếp.
- tham_so: HOTLINE (số tổng đài) và SO_NGAY_HIEN_NHAN_VIEN (còn bao nhiêu ngày trước khởi hành
  thì khách thấy tên + SĐT hướng dẫn viên / giám sát).
"""

import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models
from django.utils import timezone

THAM_SO_MOI = [
    ("HOTLINE", "1900 0000", "Số hotline công ty hiện cho khách (admin sửa lại số thật)"),
    ("SO_NGAY_HIEN_NHAN_VIEN", "3",
     "Còn bao nhiêu ngày trước khởi hành thì khách thấy thông tin nhân viên đi tour"),
]


def them_tham_so(apps, schema_editor):
    ThamSo = apps.get_model("bookings", "ThamSo")
    for ten, gia_tri, mo_ta in THAM_SO_MOI:
        ThamSo.objects.get_or_create(ten_tham_so=ten, defaults={"gia_tri": gia_tri, "mo_ta": mo_ta})


def tao_cho_hoan_cho_don_da_huy(apps, schema_editor):
    DonDatTour = apps.get_model("bookings", "DonDatTour")
    HoanTien = apps.get_model("bookings", "HoanTien")
    can_hoan = DonDatTour.objects.filter(trang_thai="DA_HUY", so_tien_hoan__gt=0)
    for don in can_hoan.filter(hoan_tien__isnull=True):
        HoanTien.objects.create(
            don=don, so_tien=don.so_tien_hoan, ngay_tao=don.ngay_huy or timezone.now()
        )


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
        ("bookings", "0004_danh_gia"),
    ]

    operations = [
        migrations.CreateModel(
            name="HoanTien",
            fields=[
                ("ma_hoan_tien", models.AutoField(primary_key=True, serialize=False)),
                ("so_tien", models.DecimalField(decimal_places=0, max_digits=14)),
                (
                    "trang_thai",
                    models.CharField(
                        choices=[
                            ("CHO_HOAN", "Chờ hoàn tiền"),
                            ("DA_HOAN", "Đã hoàn tiền"),
                        ],
                        default="CHO_HOAN",
                        max_length=20,
                    ),
                ),
                (
                    "phuong_thuc",
                    models.CharField(
                        blank=True,
                        choices=[
                            ("VNPAY", "Hoàn qua VNPay"),
                            ("CHUYEN_KHOAN", "Chuyển khoản"),
                            ("TIEN_MAT", "Tiền mặt tại văn phòng"),
                        ],
                        max_length=20,
                        null=True,
                    ),
                ),
                (
                    "ma_giao_dich",
                    models.CharField(blank=True, max_length=100, null=True),
                ),
                ("ngay_tao", models.DateTimeField(default=django.utils.timezone.now)),
                ("ngay_hoan", models.DateTimeField(blank=True, null=True)),
                (
                    "don",
                    models.OneToOneField(
                        db_column="ma_don",
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="hoan_tien",
                        to="bookings.dondattour",
                    ),
                ),
                (
                    "nguoi_xu_ly",
                    models.ForeignKey(
                        blank=True,
                        db_column="ma_tk_xu_ly",
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="accounts.taikhoan",
                    ),
                ),
            ],
            options={
                "db_table": "hoan_tien",
                "ordering": ["-ngay_tao"],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("so_tien__gt", 0)),
                        name="hoan_tien_so_tien_duong",
                    )
                ],
            },
        ),
        migrations.RunPython(them_tham_so, migrations.RunPython.noop),
        migrations.RunPython(tao_cho_hoan_cho_don_da_huy, migrations.RunPython.noop),
    ]
