import re

from rest_framework import serializers

from .models import DanhGia, DonDatTour, HanhKhach, ThanhToan


class HanhKhachVaoSerializer(serializers.Serializer):
    ho_ten = serializers.CharField(max_length=100)
    ngay_sinh = serializers.DateField()
    gioi_tinh = serializers.ChoiceField(
        choices=HanhKhach.GioiTinh.choices, required=False, allow_null=True
    )
    so_dien_thoai = serializers.CharField(
        max_length=15, required=False, allow_blank=True, allow_null=True
    )
    # Nhóm khách đã chọn ở trang tour ("Người lớn" / "Trẻ em" / "Em bé").
    # Có gửi -> ngày sinh phải khớp nhóm, KHÔNG tự đổi nhóm (báo lỗi để khách sửa).
    nhom_du_kien = serializers.CharField(max_length=50, required=False, allow_blank=True)

    def validate_ho_ten(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Vui lòng nhập họ tên hành khách.")
        return value


class DatTourSerializer(serializers.Serializer):
    """Dữ liệu khách gửi lên khi báo giá / đặt tour."""

    lich_khoi_hanh = serializers.IntegerField()  # = departures[i].id của API tour
    hanh_khach = HanhKhachVaoSerializer(many=True)
    ho_ten_lien_he = serializers.CharField(max_length=100, required=False)
    sdt_lien_he = serializers.CharField(max_length=15, required=False)
    email_lien_he = serializers.EmailField(max_length=254, required=False)
    phuong_thuc_tt = serializers.ChoiceField(
        choices=DonDatTour.PhuongThuc.choices, required=False
    )
    ghi_chu = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    def validate_sdt_lien_he(self, value):
        so = re.sub(r"[\s.\-]", "", value)
        if not re.fullmatch(r"0\d{9,10}", so):
            raise serializers.ValidationError(
                "Số điện thoại phải gồm 10–11 chữ số, bắt đầu bằng 0."
            )
        return so


class DatTourDayDuSerializer(DatTourSerializer):
    """Đặt tour thật: bắt buộc thông tin liên hệ + phương thức thanh toán."""

    ho_ten_lien_he = serializers.CharField(max_length=100)
    sdt_lien_he = serializers.CharField(max_length=15)
    email_lien_he = serializers.EmailField(max_length=254)
    phuong_thuc_tt = serializers.ChoiceField(choices=DonDatTour.PhuongThuc.choices)


class HanhKhachRaSerializer(serializers.ModelSerializer):
    nhom = serializers.CharField(source="nhom.ten_nhom")
    don_gia = serializers.IntegerField()  # trả số nguyên (VND), không phải chuỗi

    class Meta:
        model = HanhKhach
        fields = ["ma_hk", "ho_ten", "ngay_sinh", "gioi_tinh", "nhom", "don_gia"]


class ThanhToanRaSerializer(serializers.ModelSerializer):
    so_tien = serializers.IntegerField()

    class Meta:
        model = ThanhToan
        fields = ["ma_tt", "so_tien", "phuong_thuc", "ma_giao_dich", "ma_phan_hoi",
                  "trang_thai", "thoi_gian"]


class DanhGiaSerializer(serializers.ModelSerializer):
    """Dùng cho cả khách gửi đánh giá (so_sao, noi_dung) và hiển thị."""

    so_sao = serializers.IntegerField(min_value=1, max_value=5)
    noi_dung = serializers.CharField(max_length=2000, required=False, allow_blank=True,
                                     allow_null=True)
    ma_don = serializers.IntegerField(source="don_id", read_only=True)

    class Meta:
        model = DanhGia
        fields = ["ma_dg", "so_sao", "noi_dung", "ngay_danh_gia", "ma_don"]
        read_only_fields = ["ma_dg", "ngay_danh_gia", "ma_don"]


class DanhGiaCongKhaiSerializer(DanhGiaSerializer):
    """Hiện trên trang tour: chỉ tên rút gọn của người đánh giá (vd "Nguyễn V. A")."""

    nguoi_danh_gia = serializers.SerializerMethodField()
    ngay_khoi_hanh = serializers.DateField(source="don.lich_khoi_hanh.ngay_khoi_hanh")

    def get_nguoi_danh_gia(self, obj):
        ten = (obj.don.tai_khoan.ho_ten or "Khách").split()
        if len(ten) <= 2:
            return " ".join(ten)
        return " ".join([ten[0], *[f"{t[0]}." for t in ten[1:-1]], ten[-1]])

    class Meta(DanhGiaSerializer.Meta):
        fields = ["ma_dg", "so_sao", "noi_dung", "ngay_danh_gia", "nguoi_danh_gia",
                  "ngay_khoi_hanh"]


class DonDatTourSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source="ma_don")
    ma_tour = serializers.IntegerField(source="lich_khoi_hanh.tour.ma_tour")
    ten_tour = serializers.CharField(source="lich_khoi_hanh.tour.ten_tour")
    ngay_khoi_hanh = serializers.DateField(source="lich_khoi_hanh.ngay_khoi_hanh")
    ngay_ket_thuc = serializers.DateField(source="lich_khoi_hanh.ngay_ket_thuc")
    hanh_khach = HanhKhachRaSerializer(many=True)
    tong_tien = serializers.IntegerField()
    phi_huy = serializers.IntegerField(allow_null=True)
    so_tien_hoan = serializers.IntegerField(allow_null=True)
    duration = serializers.SerializerMethodField()
    email_tai_khoan = serializers.EmailField(source="tai_khoan.email")
    thanh_toan = ThanhToanRaSerializer(many=True)
    danh_gia = serializers.SerializerMethodField()

    def get_danh_gia(self, obj):
        dg = getattr(obj, "danh_gia", None)  # OneToOne: chưa đánh giá -> không có thuộc tính
        return DanhGiaSerializer(dg).data if dg else None

    def get_duration(self, obj):
        tour = obj.lich_khoi_hanh.tour
        return f"{tour.so_ngay} ngày {tour.so_dem} đêm"

    class Meta:
        model = DonDatTour
        fields = [
            "id", "trang_thai", "ma_tour", "ten_tour", "ngay_khoi_hanh", "ngay_ket_thuc",
            "so_nguoi_lon", "so_tre_em", "so_em_be", "tong_tien", "phuong_thuc_tt",
            "ngay_dat", "han_giu_cho", "ho_ten_lien_he", "sdt_lien_he", "email_lien_he",
            "ghi_chu", "hanh_khach", "duration",
            "ngay_huy", "ly_do_huy", "phi_huy", "so_tien_hoan",
            "email_tai_khoan", "thanh_toan", "danh_gia",
        ]
        read_only_fields = fields


class HuyDonSerializer(serializers.Serializer):
    ly_do = serializers.CharField(max_length=500, required=False, allow_blank=True)


class XacNhanThanhToanSerializer(serializers.Serializer):
    ma_giao_dich = serializers.CharField(max_length=100, required=False, allow_blank=True)


class ThongKeSerializer(serializers.Serializer):
    tu = serializers.DateField(required=False)
    den = serializers.DateField(required=False)
