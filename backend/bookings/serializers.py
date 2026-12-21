import re
from datetime import timedelta

from rest_framework import serializers

from tours.models import NhanVien, PhanCong

from . import services
from .models import DanhGia, DonDatTour, HanhKhach, MaGiamGia, ThamSo, ThanhToan

TEN_TOI_THIEU = 2  # họ tên hành khách / người liên hệ: ít nhất 2 ký tự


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
        if len(value) < TEN_TOI_THIEU:
            raise serializers.ValidationError(
                f"Họ tên hành khách phải có ít nhất {TEN_TOI_THIEU} ký tự."
            )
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
    ma_giam_gia = serializers.CharField(max_length=40, required=False, allow_blank=True)

    def validate_ma_giam_gia(self, value):
        return value.strip().upper()

    def validate_ho_ten_lien_he(self, value):
        value = " ".join(value.split())
        if len(value) < TEN_TOI_THIEU:
            raise serializers.ValidationError(
                f"Họ tên người liên hệ phải có ít nhất {TEN_TOI_THIEU} ký tự."
            )
        return value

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
    so_tien_giam = serializers.IntegerField()
    ma_giam_gia = serializers.CharField(source="ma_giam_gia.ma", allow_null=True)
    phi_huy = serializers.IntegerField(allow_null=True)
    so_tien_hoan = serializers.IntegerField(allow_null=True)
    duration = serializers.SerializerMethodField()
    email_tai_khoan = serializers.EmailField(source="tai_khoan.email")
    thanh_toan = ThanhToanRaSerializer(many=True)
    danh_gia = serializers.SerializerMethodField()
    gio_tap_trung = serializers.TimeField(source="lich_khoi_hanh.gio_tap_trung", allow_null=True)
    diem_tap_trung = serializers.CharField(source="lich_khoi_hanh.diem_tap_trung", allow_null=True)
    hotline = serializers.SerializerMethodField()
    nhan_vien = serializers.SerializerMethodField()
    ngay_hien_nhan_vien = serializers.SerializerMethodField()
    hoan_tien = serializers.SerializerMethodField()
    lich_trinh = serializers.SerializerMethodField()
    luu_tru = serializers.SerializerMethodField()
    can_mang_theo = serializers.CharField(
        source="lich_khoi_hanh.tour.can_mang_theo", allow_null=True
    )

    def get_danh_gia(self, obj):
        dg = getattr(obj, "danh_gia", None)  # OneToOne: chưa đánh giá -> không có thuộc tính
        return DanhGiaSerializer(dg).data if dg else None

    def get_duration(self, obj):
        tour = obj.lich_khoi_hanh.tour
        return f"{tour.so_ngay} ngày {tour.so_dem} đêm"

    def get_hotline(self, obj):
        return ThamSo.objects.filter(ten_tham_so="HOTLINE").values_list(
            "gia_tri", flat=True
        ).first()

    def get_nhan_vien(self, obj):
        if obj.trang_thai == DonDatTour.TrangThai.DA_HUY:
            return []
        return [{"vai_tro": pc.vai_tro, "vai_tro_hien_thi": pc.get_vai_tro_display(),
                 "ten": pc.nhan_vien.ten_nv, "so_dien_thoai": pc.nhan_vien.so_dien_thoai}
                for pc in services.nhan_vien_cho_khach(obj.lich_khoi_hanh)]

    def get_ngay_hien_nhan_vien(self, obj):
        so_ngay = ThamSo.lay_so("SO_NGAY_HIEN_NHAN_VIEN", 3)
        return obj.lich_khoi_hanh.ngay_khoi_hanh - timedelta(days=so_ngay)

    def get_hoan_tien(self, obj):
        ht = getattr(obj, "hoan_tien", None)
        if not ht:
            return None
        return {"so_tien": int(ht.so_tien), "trang_thai": ht.trang_thai,
                "trang_thai_hien_thi": ht.get_trang_thai_display(), "phuong_thuc": ht.phuong_thuc,
                "ma_giao_dich": ht.ma_giao_dich, "ngay_hoan": ht.ngay_hoan}

    def get_lich_trinh(self, obj):
        return [{"day": row.ngay_thu, "title": row.tieu_de, "content": row.noi_dung or "",
                 "meals": row.bua_an or ""}
                for row in obj.lich_khoi_hanh.tour.lich_trinh.all()]

    def get_luu_tru(self, obj):
        if obj.trang_thai == DonDatTour.TrangThai.DA_HUY:
            return []
        ngay_di = obj.lich_khoi_hanh.ngay_khoi_hanh
        return [
            {
                "dem_thu": item.dem_thu,
                "ten_khach_san": item.ten_khach_san,
                "dia_chi": item.dia_chi,
                "so_dien_thoai": item.so_dien_thoai,
                "ghi_chu": item.ghi_chu,
                "ngay": (ngay_di + timedelta(days=item.dem_thu - 1)).isoformat(),
            }
            for item in obj.lich_khoi_hanh.luu_tru.all()
        ]

    class Meta:
        model = DonDatTour
        fields = [
            "id", "trang_thai", "ma_tour", "ten_tour", "ngay_khoi_hanh", "ngay_ket_thuc",
            "so_nguoi_lon", "so_tre_em", "so_em_be", "tong_tien", "so_tien_giam",
            "ma_giam_gia", "phuong_thuc_tt",
            "ngay_dat", "han_giu_cho", "ho_ten_lien_he", "sdt_lien_he", "email_lien_he",
            "ghi_chu", "hanh_khach", "duration",
            "ngay_huy", "ly_do_huy", "phi_huy", "so_tien_hoan",
            "email_tai_khoan", "thanh_toan", "danh_gia", "gio_tap_trung", "diem_tap_trung",
            "hotline", "nhan_vien", "ngay_hien_nhan_vien", "hoan_tien", "lich_trinh",
            "can_mang_theo", "luu_tru",
        ]
        read_only_fields = fields


class MaGiamGiaSerializer(serializers.ModelSerializer):
    ma = serializers.CharField(max_length=40, validators=[])

    class Meta:
        model = MaGiamGia
        fields = [
            "ma_giam_gia", "ma", "loai", "gia_tri", "giam_toi_da", "don_toi_thieu",
            "ngay_bat_dau", "ngay_ket_thuc", "so_luot_toi_da", "so_luot_da_dung",
            "trang_thai", "ngay_tao",
        ]
        read_only_fields = ["ma_giam_gia", "so_luot_da_dung", "ngay_tao"]

    def validate_ma(self, value):
        ma = value.strip().upper()
        duplicates = MaGiamGia.objects.filter(ma=ma)
        if self.instance:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError("Mã giảm giá này đã tồn tại.")
        return ma

    def validate(self, attrs):
        instance = self.instance

        def value(name):
            return attrs.get(name, getattr(instance, name, None))

        errors = {}
        loai = value("loai")
        gia_tri = value("gia_tri")
        if loai == MaGiamGia.Loai.PHAN_TRAM:
            if gia_tri is not None and not 1 <= gia_tri <= 100:
                errors["gia_tri"] = "Giảm theo phần trăm chỉ từ 1 đến 100%."
        elif loai == MaGiamGia.Loai.SO_TIEN:
            attrs["giam_toi_da"] = None
            if gia_tri is not None and gia_tri < 1000:
                errors["gia_tri"] = "Mức giảm tiền phải từ 1.000đ."

        ngay_bat_dau = value("ngay_bat_dau")
        ngay_ket_thuc = value("ngay_ket_thuc")
        if ngay_bat_dau and ngay_ket_thuc and ngay_ket_thuc < ngay_bat_dau:
            errors["ngay_ket_thuc"] = "Ngày kết thúc phải sau hoặc bằng ngày bắt đầu."

        don_toi_thieu = value("don_toi_thieu")
        if don_toi_thieu is not None and don_toi_thieu < 0:
            errors["don_toi_thieu"] = "Đơn tối thiểu không được âm."

        so_luot_toi_da = value("so_luot_toi_da")
        if so_luot_toi_da is not None and so_luot_toi_da < 1:
            errors["so_luot_toi_da"] = "Lượt tối đa phải từ 1 trở lên hoặc để trống."
        elif (
            so_luot_toi_da is not None
            and instance
            and so_luot_toi_da < instance.so_luot_da_dung
        ):
            errors["so_luot_toi_da"] = "Không thể thấp hơn số lượt mã đã sử dụng."

        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class DonDatTourMaGiamGiaSerializer(serializers.ModelSerializer):
    email_khach = serializers.EmailField(source="tai_khoan.email")

    class Meta:
        model = DonDatTour
        fields = ["ma_don", "email_khach", "ngay_dat", "so_tien_giam"]


class MaGiamGiaCongKhaiSerializer(serializers.ModelSerializer):
    """Thông tin mã cho khách xem (không lộ số lượt đã dùng, trạng thái nội bộ)."""

    class Meta:
        model = MaGiamGia
        fields = ["ma", "loai", "gia_tri", "giam_toi_da", "don_toi_thieu", "ngay_ket_thuc"]


class HuyDonSerializer(serializers.Serializer):
    ly_do = serializers.CharField(max_length=500, required=False, allow_blank=True)


class XacNhanHoanTienSerializer(serializers.Serializer):
    phuong_thuc = serializers.ChoiceField(choices=["CHUYEN_KHOAN", "VNPAY", "TIEN_MAT"])
    ma_giao_dich = serializers.CharField(max_length=100, required=False, allow_blank=True)


class PhanCongNhanVienSerializer(serializers.ModelSerializer):
    ma_lkh = serializers.IntegerField(source="lich_khoi_hanh.ma_lkh")
    ma_tour = serializers.IntegerField(source="lich_khoi_hanh.tour.ma_tour")
    ten_tour = serializers.CharField(source="lich_khoi_hanh.tour.ten_tour")
    ngay_khoi_hanh = serializers.DateField(source="lich_khoi_hanh.ngay_khoi_hanh")
    ngay_ket_thuc = serializers.DateField(source="lich_khoi_hanh.ngay_ket_thuc")
    vai_tro_hien_thi = serializers.CharField(source="get_vai_tro_display")

    class Meta:
        model = PhanCong
        fields = [
            "ma_phan_cong", "ma_lkh", "ma_tour", "ten_tour", "ngay_khoi_hanh",
            "ngay_ket_thuc", "vai_tro", "vai_tro_hien_thi",
        ]


class NhanVienSerializer(serializers.ModelSerializer):
    phan_cong = serializers.SerializerMethodField()
    so_chuyen_sap_toi = serializers.SerializerMethodField()

    def validate_so_dien_thoai(self, value):
        value = "".join(value.split())
        trung = NhanVien.objects.filter(so_dien_thoai=value)
        if self.instance:
            trung = trung.exclude(pk=self.instance.pk)
        if trung.exists():
            raise serializers.ValidationError("Số điện thoại này đã có nhân viên khác dùng.")
        return value

    def _phan_cong(self, obj):
        rows = getattr(obj, "phan_cong_hien_thi", None)
        if rows is not None:
            return rows
        return obj.phan_cong.filter(
            lich_khoi_hanh__ngay_ket_thuc__gte=services.ngay_hom_nay_viet_nam()
        ).select_related("lich_khoi_hanh__tour").order_by(
            "lich_khoi_hanh__ngay_khoi_hanh", "ma_phan_cong"
        )

    def get_phan_cong(self, obj):
        return PhanCongNhanVienSerializer(self._phan_cong(obj), many=True).data

    def get_so_chuyen_sap_toi(self, obj):
        count = getattr(obj, "so_chuyen_sap_toi", None)
        if count is not None:
            return count
        return len(self._phan_cong(obj))

    class Meta:
        model = NhanVien
        fields = [
            "ma_nv", "ten_nv", "so_dien_thoai", "trang_thai", "phan_cong",
            "so_chuyen_sap_toi",
        ]
        read_only_fields = ["ma_nv"]


class PhanCongSerializer(serializers.Serializer):
    ma_nv = serializers.IntegerField(min_value=1)
    vai_tro = serializers.ChoiceField(choices=PhanCong.VaiTro.choices)


class XacNhanThanhToanSerializer(serializers.Serializer):
    ma_giao_dich = serializers.CharField(max_length=100, required=False, allow_blank=True)


class ThongKeSerializer(serializers.Serializer):
    tu = serializers.DateField(required=False)
    den = serializers.DateField(required=False)
