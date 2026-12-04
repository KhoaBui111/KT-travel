import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("bookings", "0005_hoan_tien")]

    operations = [
        migrations.CreateModel(
            name="MaGiamGia",
            fields=[
                ("ma_giam_gia", models.AutoField(primary_key=True, serialize=False)),
                ("ma", models.CharField(max_length=40, unique=True)),
                ("loai", models.CharField(choices=[("PHAN_TRAM", "Phần trăm"),
                                                    ("SO_TIEN", "Số tiền")], max_length=20)),
                ("gia_tri", models.DecimalField(decimal_places=0, max_digits=14)),
                ("giam_toi_da", models.DecimalField(blank=True, decimal_places=0,
                                                     max_digits=14, null=True)),
                ("don_toi_thieu", models.DecimalField(decimal_places=0, default=0,
                                                       max_digits=14)),
                ("ngay_bat_dau", models.DateField()),
                ("ngay_ket_thuc", models.DateField()),
                ("so_luot_toi_da", models.PositiveIntegerField(blank=True, null=True)),
                ("so_luot_da_dung", models.PositiveIntegerField(default=0)),
                ("trang_thai", models.CharField(choices=[("HOAT_DONG", "Hoạt động"),
                                                          ("TAM_DUNG", "Tạm dừng")],
                                                 default="HOAT_DONG", max_length=20)),
                ("ngay_tao", models.DateTimeField(default=django.utils.timezone.now)),
            ],
            options={
                "db_table": "ma_giam_gia",
                "constraints": [
                    models.CheckConstraint(condition=models.Q(("loai__in",
                        ["PHAN_TRAM", "SO_TIEN"])), name="mgg_loai_hop_le"),
                    models.CheckConstraint(condition=models.Q(("trang_thai__in",
                        ["HOAT_DONG", "TAM_DUNG"])), name="mgg_trang_thai_hop_le"),
                    models.CheckConstraint(condition=models.Q(("gia_tri__gt", 0)),
                                           name="mgg_gia_tri_duong"),
                    models.CheckConstraint(condition=(models.Q(("loai", "SO_TIEN"))
                        | models.Q(("gia_tri__lte", 100))), name="mgg_phan_tram_toi_da_100"),
                    models.CheckConstraint(
                        condition=(
                            models.Q(loai="SO_TIEN", giam_toi_da__isnull=True)
                            | models.Q(loai="PHAN_TRAM", giam_toi_da__gt=0)
                            | models.Q(loai="PHAN_TRAM", giam_toi_da__isnull=True)
                        ),
                        name="mgg_giam_toi_da_hop_le",
                    ),
                    models.CheckConstraint(condition=models.Q(("don_toi_thieu__gte", 0)),
                                           name="mgg_don_toi_thieu_khong_am"),
                    models.CheckConstraint(condition=models.Q(("ngay_ket_thuc__gte",
                        models.F("ngay_bat_dau"))), name="mgg_ngay_hop_le"),
                    models.CheckConstraint(condition=(models.Q(("so_luot_toi_da__isnull", True))
                        | models.Q(("so_luot_da_dung__lte", models.F("so_luot_toi_da")))),
                        name="mgg_luot_dung_hop_le"),
                ],
            },
        ),
        migrations.AddField(
            model_name="dondattour",
            name="ma_giam_gia",
            field=models.ForeignKey(blank=True, db_column="ma_giam_gia", null=True,
                on_delete=django.db.models.deletion.PROTECT, related_name="don_dat",
                to="bookings.magiamgia"),
        ),
    ]
