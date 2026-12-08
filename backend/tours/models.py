"""Tour và Lịch khởi hành, dùng đúng 2 bảng `tour` và `lich_khoi_hanh` trong thiết kế CSDL.

(Bảng cũ `tours_tour` không còn dùng; dữ liệu đã được chép sang bảng `tour`
bằng migration 0005_chep_du_lieu_tour_cu.)
"""

from django.db import models
from django.db.models import F, Q

from accounts.models import TaiKhoan


class Tour(models.Model):
    class TrangThai(models.TextChoices):
        DANG_BAN = "DANG_BAN", "Đang bán"
        NGUNG_BAN = "NGUNG_BAN", "Ngừng bán"

    ma_tour = models.AutoField(primary_key=True)
    ten_tour = models.CharField(max_length=200)
    diem_khoi_hanh = models.CharField(max_length=100)
    diem_den = models.CharField(max_length=100)
    # "Việt Nam" = tour trong nước; khác = tour nước ngoài (thêm ở migration 0006)
    quoc_gia = models.CharField(max_length=100, default="Việt Nam")
    so_ngay = models.SmallIntegerField()
    so_dem = models.SmallIntegerField()
    phuong_tien = models.CharField(max_length=100, null=True, blank=True)
    mo_ta = models.TextField(null=True, blank=True)
    hinh_anh = models.TextField(null=True, blank=True)  # ảnh đại diện (URL)
    gia_co_ban = models.DecimalField(max_digits=14, decimal_places=0)
    phu_thu_phong_don = models.DecimalField(max_digits=14, decimal_places=0, default=0)
    trang_thai = models.CharField(
        max_length=20, choices=TrangThai.choices, default=TrangThai.DANG_BAN
    )
    # 3 cột bổ sung cho giao diện web (thêm ở migration 0004)
    diem_noi_bat = models.JSONField(default=list, blank=True)  # danh sách chuỗi
    thu_vien_anh = models.JSONField(default=list, blank=True)  # danh sách URL / data URL
    # Thông tin chuyến đi cho khách (thêm ở migration 0008); mỗi dòng 1 ý
    bao_gom = models.TextField(null=True, blank=True)
    khong_bao_gom = models.TextField(null=True, blank=True)
    can_mang_theo = models.TextField(null=True, blank=True)
    luu_y = models.TextField(null=True, blank=True)
    ngay_tao = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tour"
        ordering = ["-ngay_tao", "-ma_tour"]
        constraints = [
            models.CheckConstraint(condition=Q(so_ngay__gte=1), name="tour_so_ngay_hop_le"),
            models.CheckConstraint(
                condition=Q(so_dem__gte=F("so_ngay") - 1, so_dem__lte=F("so_ngay")),
                name="tour_so_dem_hop_le",
            ),
        ]

    TRONG_NUOC = "Việt Nam"

    @property
    def la_trong_nuoc(self):
        return self.quoc_gia == self.TRONG_NUOC

    def __str__(self):
        return self.ten_tour


class TourYeuThich(models.Model):
    ma_tour_yeu_thich = models.AutoField(primary_key=True)
    ngay_tao = models.DateTimeField(auto_now_add=True)
    tai_khoan = models.ForeignKey(
        TaiKhoan, on_delete=models.CASCADE, db_column="ma_tk", related_name="tour_yeu_thich"
    )
    tour = models.ForeignKey(
        Tour, on_delete=models.CASCADE, db_column="ma_tour", related_name="yeu_thich_boi"
    )

    class Meta:
        db_table = "tour_yeu_thich"
        constraints = [
            models.UniqueConstraint(
                fields=("tai_khoan", "tour"), name="tour_yeu_thich_tk_tour_uniq"
            )
        ]


class LichKhoiHanh(models.Model):
    """Một đợt khởi hành cụ thể của tour; số chỗ còn lại = tong_so_cho - so_cho_da_dat."""

    class TrangThai(models.TextChoices):
        MO_BAN = "MO_BAN", "Mở bán"
        DA_DONG = "DA_DONG", "Đã đóng"
        DA_HUY = "DA_HUY", "Đã huỷ"

    class LoaiNgay(models.TextChoices):
        THUONG = "THUONG", "Ngày thường"
        LE_TET = "LE_TET", "Lễ, Tết"

    ma_lkh = models.AutoField(primary_key=True)
    ngay_khoi_hanh = models.DateField()
    ngay_ket_thuc = models.DateField()
    gio_tap_trung = models.TimeField(null=True, blank=True)
    diem_tap_trung = models.CharField(max_length=255, null=True, blank=True)
    gia_nguoi_lon = models.DecimalField(max_digits=14, decimal_places=0)
    tong_so_cho = models.IntegerField()
    so_cho_da_dat = models.IntegerField(default=0)
    loai_ngay = models.CharField(
        max_length=20, choices=LoaiNgay.choices, default=LoaiNgay.THUONG
    )
    trang_thai = models.CharField(
        max_length=20, choices=TrangThai.choices, default=TrangThai.MO_BAN
    )
    tour = models.ForeignKey(
        Tour,
        on_delete=models.PROTECT,  # = ON DELETE RESTRICT trong CSDL
        db_column="ma_tour",
        related_name="lich_khoi_hanh",
    )

    class Meta:
        db_table = "lich_khoi_hanh"
        ordering = ["ngay_khoi_hanh"]
        constraints = [
            models.CheckConstraint(
                condition=Q(ngay_ket_thuc__gte=F("ngay_khoi_hanh")), name="lkh_ngay_hop_le"
            ),
            models.CheckConstraint(
                condition=Q(so_cho_da_dat__gte=0, so_cho_da_dat__lte=F("tong_so_cho")),
                name="lkh_khong_vuot_so_cho",
            ),
        ]

    @property
    def con_cho(self):
        return self.tong_so_cho - self.so_cho_da_dat

    def __str__(self):
        return f"{self.tour} - {self.ngay_khoi_hanh}"


class LuuTru(models.Model):
    ma_luu_tru = models.AutoField(primary_key=True)
    lich_khoi_hanh = models.ForeignKey(
        LichKhoiHanh,
        on_delete=models.CASCADE,
        db_column="ma_lkh",
        related_name="luu_tru",
    )
    dem_thu = models.SmallIntegerField()
    ten_khach_san = models.CharField(max_length=150)
    dia_chi = models.CharField(max_length=255)
    so_dien_thoai = models.CharField(max_length=20, null=True, blank=True)
    ghi_chu = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = "luu_tru"
        ordering = ["dem_thu"]
        constraints = [
            models.UniqueConstraint(
                fields=["lich_khoi_hanh", "dem_thu"], name="luu_tru_lkh_dem_uniq"
            ),
            models.CheckConstraint(condition=Q(dem_thu__gte=1), name="luu_tru_dem_positive"),
        ]


class LichTrinh(models.Model):
    """Lịch trình từng ngày của tour (bảng `lich_trinh` có sẵn trong thiết kế CSDL)."""

    ma_lich_trinh = models.AutoField(primary_key=True)
    ngay_thu = models.SmallIntegerField()
    tieu_de = models.CharField(max_length=200)
    noi_dung = models.TextField(null=True, blank=True)
    bua_an = models.CharField(max_length=50, null=True, blank=True)  # "Sáng, Trưa, Tối"
    tour = models.ForeignKey(
        Tour, on_delete=models.CASCADE, db_column="ma_tour", related_name="lich_trinh"
    )

    class Meta:
        db_table = "lich_trinh"
        ordering = ["tour", "ngay_thu"]
        constraints = [
            models.UniqueConstraint(
                fields=["tour", "ngay_thu"], name="lich_trinh_ma_tour_ngay_thu_key"
            ),
            models.CheckConstraint(condition=Q(ngay_thu__gte=1), name="lich_trinh_ngay_thu_check"),
        ]

    def __str__(self):
        return f"{self.tour} - Ngày {self.ngay_thu}: {self.tieu_de}"


class NhanVien(models.Model):
    """Nhân viên đi tour (hướng dẫn viên, giám sát, điều hành). Không xoá, chỉ cho nghỉ việc."""

    class TrangThai(models.TextChoices):
        DANG_LAM = "DANG_LAM", "Đang làm"
        NGHI_VIEC = "NGHI_VIEC", "Nghỉ việc"

    ma_nv = models.AutoField(primary_key=True)
    ten_nv = models.CharField(max_length=100)
    so_dien_thoai = models.CharField(max_length=15)
    trang_thai = models.CharField(
        max_length=20, choices=TrangThai.choices, default=TrangThai.DANG_LAM
    )

    class Meta:
        db_table = "nhan_vien"
        ordering = ["ten_nv"]

    def __str__(self):
        return self.ten_nv


class PhanCong(models.Model):
    """Nhân viên nào đi chuyến (lịch khởi hành) nào, với vai trò gì."""

    class VaiTro(models.TextChoices):
        HUONG_DAN_VIEN = "HUONG_DAN_VIEN", "Hướng dẫn viên"
        GIAM_SAT = "GIAM_SAT", "Giám sát tour"
        DIEU_HANH = "DIEU_HANH", "Trực điều hành"

    ma_phan_cong = models.AutoField(primary_key=True)
    vai_tro = models.CharField(max_length=20, choices=VaiTro.choices)
    lich_khoi_hanh = models.ForeignKey(
        LichKhoiHanh, on_delete=models.CASCADE, db_column="ma_lkh", related_name="phan_cong"
    )
    nhan_vien = models.ForeignKey(
        NhanVien, on_delete=models.PROTECT, db_column="ma_nv", related_name="phan_cong"
    )

    class Meta:
        db_table = "phan_cong"
        ordering = ["lich_khoi_hanh", "vai_tro"]
        constraints = [
            # 1 nhân viên chỉ nhận 1 vai trò trong cùng 1 chuyến
            models.UniqueConstraint(
                fields=["lich_khoi_hanh", "nhan_vien"], name="phan_cong_mot_nv_mot_vai_tro"
            ),
        ]

    def __str__(self):
        return f"{self.lich_khoi_hanh} - {self.get_vai_tro_display()}: {self.nhan_vien}"


class NgayLe(models.Model):
    """Ngày lễ, Tết (bảng `ngay_le`). Lịch khởi hành chạm ngày lễ -> loai_ngay = LE_TET
    -> phí huỷ tính theo dòng LE_TET của bảng chinh_sach_huy."""

    ma_ngay_le = models.AutoField(primary_key=True)
    ngay = models.DateField(unique=True)
    ten_ngay_le = models.CharField(max_length=100)

    class Meta:
        db_table = "ngay_le"
        ordering = ["ngay"]

    def __str__(self):
        return f"{self.ngay} - {self.ten_ngay_le}"


def loai_ngay_cua(ngay_di, ngay_ve):
    """Chuyến đi (từ ngày đi tới ngày về) có chạm ngày lễ nào không -> LE_TET / THUONG."""
    co_le = NgayLe.objects.filter(ngay__gte=ngay_di, ngay__lte=ngay_ve).exists()
    return LichKhoiHanh.LoaiNgay.LE_TET if co_le else LichKhoiHanh.LoaiNgay.THUONG

