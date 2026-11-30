"""Bảng thanh_toan - cùng cách với 0001/0002:
PostgreSQL dùng đúng SQL của schema.sql + IF NOT EXISTS (csdl-baocao đã có bảng thì giữ nguyên)."""

from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


SQL_TAO_BANG = """
CREATE TABLE IF NOT EXISTS thanh_toan (
    ma_tt           INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    so_tien         NUMERIC(14,0) NOT NULL CHECK (so_tien > 0),
    phuong_thuc     VARCHAR(20)   NOT NULL
                    CHECK (phuong_thuc IN ('VNPAY', 'CHUYEN_KHOAN', 'VAN_PHONG')),
    ma_giao_dich    VARCHAR(100)  UNIQUE,
    ma_phan_hoi     VARCHAR(10),
    trang_thai      VARCHAR(20)   NOT NULL DEFAULT 'DANG_XU_LY'
                    CHECK (trang_thai IN ('DANG_XU_LY', 'THANH_CONG', 'THAT_BAI')),
    thoi_gian       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    ma_don          INTEGER NOT NULL REFERENCES don_dat_tour (ma_don) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_tt_don ON thanh_toan (ma_don);
"""


def tao_bang(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(SQL_TAO_BANG)
    else:
        schema_editor.create_model(apps.get_model("bookings", "ThanhToan"))


class Migration(migrations.Migration):

    dependencies = [
        ("bookings", "0002_chinh_sach_huy"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(state_operations=[
            migrations.CreateModel(
                name="ThanhToan",
                fields=[
                    ("ma_tt", models.AutoField(primary_key=True, serialize=False)),
                    ("so_tien", models.DecimalField(decimal_places=0, max_digits=14)),
                    ("phuong_thuc", models.CharField(max_length=20, choices=[
                        ("VNPAY", "VNPay"), ("CHUYEN_KHOAN", "Chuyển khoản"),
                        ("VAN_PHONG", "Thanh toán tại văn phòng")])),
                    ("ma_giao_dich", models.CharField(blank=True, max_length=100, null=True, unique=True)),
                    ("ma_phan_hoi", models.CharField(blank=True, max_length=10, null=True)),
                    ("trang_thai", models.CharField(default="DANG_XU_LY", max_length=20, choices=[
                        ("DANG_XU_LY", "Đang xử lý"), ("THANH_CONG", "Thành công"),
                        ("THAT_BAI", "Thất bại")])),
                    ("thoi_gian", models.DateTimeField(default=django.utils.timezone.now)),
                    ("don", models.ForeignKey(
                        db_column="ma_don", on_delete=django.db.models.deletion.PROTECT,
                        related_name="thanh_toan", to="bookings.dondattour")),
                ],
                options={"db_table": "thanh_toan", "ordering": ["-thoi_gian"]},
            ),
        ]),
        migrations.RunPython(tao_bang, migrations.RunPython.noop),
    ]
