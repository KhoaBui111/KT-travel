"""Đặt tour: dùng đúng các bảng thiết kế `nhom_tuoi`, `tham_so`, `don_dat_tour`, `hanh_khach`."""

from django.db import models
from django.utils import timezone

from accounts.models import TaiKhoan
from tours.models import LichKhoiHanh


class NhomTuoi(models.Model):
    """Người lớn 100% · Trẻ em 75% · Em bé 0% (không chiếm chỗ)."""

    ma_nhom = models.AutoField(primary_key=True)
    ten_nhom = models.CharField(max_length=50, unique=True)
    tuoi_tu = models.SmallIntegerField()
    tuoi_den = models.SmallIntegerField()
    ty_le_gia = models.DecimalField(max_digits=5, decimal_places=2)  # % giá người lớn
    chiem_cho = models.BooleanField(default=True)

    class Meta:
        db_table = "nhom_tuoi"
        ordering = ["-tuoi_tu"]

    def __str__(self):
        return self.ten_nhom


class ThamSo(models.Model):
    """Tham số hệ thống, ví dụ GIU_CHO_VNPAY_PHUT = 30."""

    ma_tham_so = models.AutoField(primary_key=True)
    ten_tham_so = models.CharField(max_length=50, unique=True)
    gia_tri = models.CharField(max_length=100)
    mo_ta = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = "tham_so"

    @classmethod
    def lay_so(cls, ten, mac_dinh):
        try:
            return int(cls.objects.get(ten_tham_so=ten).gia_tri)
        except (cls.DoesNotExist, ValueError):
            return mac_dinh


class DonDatTour(models.Model):
    class TrangThai(models.TextChoices):
        CHO_THANH_TOAN = "CHO_THANH_TOAN", "Chờ thanh toán"
        DA_XAC_NHAN = "DA_XAC_NHAN", "Đã xác nhận"
        HOAN_THANH = "HOAN_THANH", "Hoàn thành"
        DA_HUY = "DA_HUY", "Đã huỷ"

    class PhuongThuc(models.TextChoices):
        VNPAY = "VNPAY", "VNPay"
        CHUYEN_KHOAN = "CHUYEN_KHOAN", "Chuyển khoản"
        VAN_PHONG = "VAN_PHONG", "Thanh toán tại văn phòng"

    ma_don = models.AutoField(primary_key=True)
    ho_ten_lien_he = models.CharField(max_length=100)
    sdt_lien_he = models.CharField(max_length=15)
    email_lien_he = models.EmailField(max_length=254)
    so_nguoi_lon = models.SmallIntegerField()
    so_tre_em = models.SmallIntegerField(default=0)
    so_em_be = models.SmallIntegerField(default=0)
    so_phong_don = models.SmallIntegerField(default=0)
    phu_thu = models.DecimalField(max_digits=14, decimal_places=0, default=0)
    tong_tien = models.DecimalField(max_digits=14, decimal_places=0)
    trang_thai = models.CharField(
        max_length=20, choices=TrangThai.choices, default=TrangThai.CHO_THANH_TOAN
    )
    ngay_dat = models.DateTimeField(default=timezone.now)
    han_giu_cho = models.DateTimeField()
    phuong_thuc_tt = models.CharField(max_length=20, choices=PhuongThuc.choices)
    so_tien_giam = models.DecimalField(max_digits=14, decimal_places=0, default=0)
    ghi_chu = models.TextField(null=True, blank=True)
    ngay_huy = models.DateTimeField(null=True, blank=True)
    ly_do_huy = models.TextField(null=True, blank=True)
    phi_huy = models.DecimalField(max_digits=14, decimal_places=0, null=True, blank=True)
    so_tien_hoan = models.DecimalField(max_digits=14, decimal_places=0, null=True, blank=True)
    ma_km = models.IntegerField(null=True, blank=True)  # mã khuyến mãi (chưa dùng)
    tai_khoan = models.ForeignKey(
        TaiKhoan, on_delete=models.PROTECT, db_column="ma_tk", related_name="don_dat"
    )
    lich_khoi_hanh = models.ForeignKey(
        LichKhoiHanh, on_delete=models.PROTECT, db_column="ma_lkh", related_name="don_dat"
    )
    ma_giam_gia = models.ForeignKey(
        "MaGiamGia", on_delete=models.PROTECT, db_column="ma_giam_gia",
        null=True, blank=True, related_name="don_dat",
    )

    class Meta:
        db_table = "don_dat_tour"
        ordering = ["-ngay_dat"]

    def __str__(self):
        return f"Đơn #{self.ma_don}"


class MaGiamGia(models.Model):
    class Loai(models.TextChoices):
        PHAN_TRAM = "PHAN_TRAM", "Phần trăm"
        SO_TIEN = "SO_TIEN", "Số tiền"

    class TrangThai(models.TextChoices):
        HOAT_DONG = "HOAT_DONG", "Hoạt động"
        TAM_DUNG = "TAM_DUNG", "Tạm dừng"

    ma_giam_gia = models.AutoField(primary_key=True)
    ma = models.CharField(max_length=40, unique=True)
    loai = models.CharField(max_length=20, choices=Loai.choices)
    gia_tri = models.DecimalField(max_digits=14, decimal_places=0)
    giam_toi_da = models.DecimalField(max_digits=14, decimal_places=0, null=True, blank=True)
    don_toi_thieu = models.DecimalField(max_digits=14, decimal_places=0, default=0)
    ngay_bat_dau = models.DateField()
    ngay_ket_thuc = models.DateField()
    so_luot_toi_da = models.PositiveIntegerField(null=True, blank=True)
    so_luot_da_dung = models.PositiveIntegerField(default=0)
    trang_thai = models.CharField(
        max_length=20, choices=TrangThai.choices, default=TrangThai.HOAT_DONG
    )
    ngay_tao = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "ma_giam_gia"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(loai__in=["PHAN_TRAM", "SO_TIEN"]), name="mgg_loai_hop_le"
            ),
            models.CheckConstraint(
                condition=models.Q(trang_thai__in=["HOAT_DONG", "TAM_DUNG"]),
                name="mgg_trang_thai_hop_le",
            ),
            models.CheckConstraint(condition=models.Q(gia_tri__gt=0), name="mgg_gia_tri_duong"),
            models.CheckConstraint(
                condition=(models.Q(loai="SO_TIEN") | models.Q(gia_tri__lte=100)),
                name="mgg_phan_tram_toi_da_100",
            ),
            models.CheckConstraint(
                condition=(models.Q(loai="SO_TIEN", giam_toi_da__isnull=True)
                           | models.Q(loai="PHAN_TRAM", giam_toi_da__gt=0)
                           | models.Q(loai="PHAN_TRAM", giam_toi_da__isnull=True)),
                name="mgg_giam_toi_da_hop_le",
            ),
            models.CheckConstraint(
                condition=models.Q(don_toi_thieu__gte=0), name="mgg_don_toi_thieu_khong_am"
            ),
            models.CheckConstraint(
                condition=models.Q(ngay_ket_thuc__gte=models.F("ngay_bat_dau")),
                name="mgg_ngay_hop_le",
            ),
            models.CheckConstraint(
                condition=(models.Q(so_luot_toi_da__isnull=True)
                           | models.Q(so_luot_da_dung__lte=models.F("so_luot_toi_da"))),
                name="mgg_luot_dung_hop_le",
            ),
        ]

    def save(self, *args, **kwargs):
        self.ma = self.ma.strip().upper()
        return super().save(*args, **kwargs)


class HanhKhach(models.Model):
    class GioiTinh(models.TextChoices):
        NAM = "NAM", "Nam"
        NU = "NU", "Nữ"
        KHAC = "KHAC", "Khác"

    ma_hk = models.AutoField(primary_key=True)
    ho_ten = models.CharField(max_length=100)
    ngay_sinh = models.DateField()
    gioi_tinh = models.CharField(max_length=10, choices=GioiTinh.choices, null=True, blank=True)
    so_dien_thoai = models.CharField(max_length=15, null=True, blank=True)
    don_gia = models.DecimalField(max_digits=14, decimal_places=0)  # giá chốt lúc đặt
    don = models.ForeignKey(
        DonDatTour, on_delete=models.CASCADE, db_column="ma_don", related_name="hanh_khach"
    )
    nhom = models.ForeignKey(NhomTuoi, on_delete=models.PROTECT, db_column="ma_nhom")

    class Meta:
        db_table = "hanh_khach"
        ordering = ["ma_hk"]


class ChinhSachHuy(models.Model):
    """Phí huỷ (% tổng tiền) theo số ngày báo trước ngày khởi hành.

    VD ngày thường: >= 15 ngày: 0% · 8–14: 30% · 3–7: 50% · 0–2: 100%.
    so_ngay_den = NULL nghĩa là "trở lên".
    """

    ma_cs = models.AutoField(primary_key=True)
    loai_ngay = models.CharField(max_length=20)  # THUONG / LE_TET (= lich_khoi_hanh.loai_ngay)
    so_ngay_tu = models.SmallIntegerField()
    so_ngay_den = models.SmallIntegerField(null=True, blank=True)
    ty_le_phi = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        db_table = "chinh_sach_huy"
        ordering = ["loai_ngay", "-so_ngay_tu"]


class ThanhToan(models.Model):
    """Mỗi lần khách bấm thanh toán = 1 dòng. VNPay: ma_giao_dich = vnp_TxnRef."""

    class TrangThai(models.TextChoices):
        DANG_XU_LY = "DANG_XU_LY", "Đang xử lý"
        THANH_CONG = "THANH_CONG", "Thành công"
        THAT_BAI = "THAT_BAI", "Thất bại"

    ma_tt = models.AutoField(primary_key=True)
    so_tien = models.DecimalField(max_digits=14, decimal_places=0)
    phuong_thuc = models.CharField(max_length=20, choices=DonDatTour.PhuongThuc.choices)
    ma_giao_dich = models.CharField(max_length=100, unique=True, null=True, blank=True)
    ma_phan_hoi = models.CharField(max_length=10, null=True, blank=True)  # vnp_ResponseCode
    trang_thai = models.CharField(
        max_length=20, choices=TrangThai.choices, default=TrangThai.DANG_XU_LY
    )
    thoi_gian = models.DateTimeField(default=timezone.now)
    don = models.ForeignKey(
        DonDatTour, on_delete=models.PROTECT, db_column="ma_don", related_name="thanh_toan"
    )

    class Meta:
        db_table = "thanh_toan"
        ordering = ["-thoi_gian"]

    def __str__(self):
        return f"TT #{self.ma_tt} - đơn #{self.don_id}"


class DanhGia(models.Model):
    """Mỗi đơn HOÀN THÀNH được đánh giá tối đa 1 lần (ma_don UNIQUE -> quan hệ 1 - 0..1)."""

    ma_dg = models.AutoField(primary_key=True)
    so_sao = models.SmallIntegerField()  # 1..5
    noi_dung = models.TextField(null=True, blank=True)
    ngay_danh_gia = models.DateTimeField(default=timezone.now)
    don = models.OneToOneField(
        DonDatTour, on_delete=models.CASCADE, db_column="ma_don", related_name="danh_gia"
    )

    class Meta:
        db_table = "danh_gia"
        ordering = ["-ngay_danh_gia"]

    def __str__(self):
        return f"{self.so_sao}★ - đơn #{self.don_id}"


class HoanTien(models.Model):
    """Ghi nhận việc trả lại tiền cho khách sau khi huỷ đơn đã thanh toán (quan hệ 1 - 0..1).

    Huỷ đơn có so_tien_hoan > 0 -> hệ thống tạo dòng CHO_HOAN.
    Admin chuyển tiền xong, bấm "Đã hoàn tiền" -> DA_HOAN (+ cách hoàn, mã giao dịch, ai xử lý).
    """

    class TrangThai(models.TextChoices):
        CHO_HOAN = "CHO_HOAN", "Chờ hoàn tiền"
        DA_HOAN = "DA_HOAN", "Đã hoàn tiền"

    class PhuongThuc(models.TextChoices):
        VNPAY = "VNPAY", "Hoàn qua VNPay"
        CHUYEN_KHOAN = "CHUYEN_KHOAN", "Chuyển khoản"
        TIEN_MAT = "TIEN_MAT", "Tiền mặt tại văn phòng"

    ma_hoan_tien = models.AutoField(primary_key=True)
    so_tien = models.DecimalField(max_digits=14, decimal_places=0)
    trang_thai = models.CharField(
        max_length=20, choices=TrangThai.choices, default=TrangThai.CHO_HOAN
    )
    phuong_thuc = models.CharField(
        max_length=20, choices=PhuongThuc.choices, null=True, blank=True
    )
    ma_giao_dich = models.CharField(max_length=100, null=True, blank=True)
    ngay_tao = models.DateTimeField(default=timezone.now)
    ngay_hoan = models.DateTimeField(null=True, blank=True)
    don = models.OneToOneField(
        DonDatTour, on_delete=models.PROTECT, db_column="ma_don", related_name="hoan_tien"
    )
    nguoi_xu_ly = models.ForeignKey(
        TaiKhoan, on_delete=models.PROTECT, db_column="ma_tk_xu_ly",
        null=True, blank=True, related_name="+",
    )

    class Meta:
        db_table = "hoan_tien"
        ordering = ["-ngay_tao"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(so_tien__gt=0), name="hoan_tien_so_tien_duong"
            ),
        ]

    def __str__(self):
        return f"Hoàn {self.so_tien} - đơn #{self.don_id} ({self.get_trang_thai_display()})"
