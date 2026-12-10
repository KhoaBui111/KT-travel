from django.contrib.auth.hashers import check_password, make_password
from django.db import models


class TaiKhoan(models.Model):
    """Thực thể TaiKhoan (mục V báo cáo tuần 3): khách hàng và quản trị viên."""

    class VaiTro(models.TextChoices):
        KHACH_HANG = "KHACH_HANG", "Khách hàng"
        QUAN_TRI = "QUAN_TRI", "Quản trị viên"

    class TrangThai(models.TextChoices):
        HOAT_DONG = "HOAT_DONG", "Hoạt động"
        BI_KHOA = "BI_KHOA", "Bị khóa"

    ma_tk = models.AutoField(primary_key=True)
    email = models.EmailField(max_length=254, unique=True)
    mat_khau = models.CharField(max_length=255)  # chỉ lưu chuỗi ĐÃ BĂM
    ho_ten = models.CharField(max_length=100)
    so_dien_thoai = models.CharField(max_length=15, null=True, blank=True)
    dia_chi = models.CharField(max_length=255, null=True, blank=True)
    ngay_sinh = models.DateField(null=True, blank=True)
    vai_tro = models.CharField(max_length=20, choices=VaiTro.choices, default=VaiTro.KHACH_HANG)
    trang_thai = models.CharField(
        max_length=20, choices=TrangThai.choices, default=TrangThai.HOAT_DONG
    )
    ngay_tao = models.DateTimeField(auto_now_add=True)
    dung_mk_tam = models.BooleanField(default=False)

    class Meta:
        db_table = "tai_khoan"  # trùng tên bảng trong schema.sql / ERD
        ordering = ["ma_tk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(vai_tro__in=["KHACH_HANG", "QUAN_TRI"]),
                name="tai_khoan_vai_tro_hop_le",
            ),
            models.CheckConstraint(
                condition=models.Q(trang_thai__in=["HOAT_DONG", "BI_KHOA"]),
                name="tai_khoan_trang_thai_hop_le",
            ),
        ]

    # DRF (IsAuthenticated) hỏi thuộc tính này để biết request đã đăng nhập chưa
    is_authenticated = True

    def set_mat_khau(self, mat_khau_goc):
        self.mat_khau = make_password(mat_khau_goc)

    def kiem_tra_mat_khau(self, mat_khau_goc):
        return check_password(mat_khau_goc, self.mat_khau)

    def __str__(self):
        return self.email


class YeuCauMatKhau(models.Model):
    class TrangThai(models.TextChoices):
        CHO_XU_LY = "CHO_XU_LY", "Chờ xử lý"
        DA_XU_LY = "DA_XU_LY", "Đã xử lý"
        TU_CHOI = "TU_CHOI", "Từ chối"

    ma_yeu_cau = models.AutoField(primary_key=True)
    tai_khoan = models.ForeignKey(
        TaiKhoan,
        on_delete=models.SET_NULL,
        related_name="yeu_cau_mat_khau",
        null=True,
        blank=True,
    )
    email = models.EmailField(max_length=254)
    ho_ten = models.CharField(max_length=100)
    so_dien_thoai = models.CharField(max_length=15)
    ly_do = models.CharField(max_length=500)
    trang_thai = models.CharField(
        max_length=12, choices=TrangThai.choices, default=TrangThai.CHO_XU_LY
    )
    ngay_tao = models.DateTimeField(auto_now_add=True)
    ngay_xu_ly = models.DateTimeField(null=True, blank=True)
    nguoi_xu_ly = models.ForeignKey(
        TaiKhoan,
        on_delete=models.SET_NULL,
        related_name="yeu_cau_mat_khau_da_xu_ly",
        null=True,
        blank=True,
    )
    ghi_chu_admin = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        db_table = "yeu_cau_mat_khau"
        ordering = ["-ngay_tao", "-ma_yeu_cau"]
