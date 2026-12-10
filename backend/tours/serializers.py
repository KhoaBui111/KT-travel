"""Chuyển đổi giữa JSON của API và 2 bảng `tour` / `lich_khoi_hanh`.

Tên trường API giữ NGUYÊN như trước (name, price, duration, dates...) để frontend
không phải sửa; bên dưới được ghi vào đúng cột tiếng Việt trong thiết kế.
Trường mới: `departures` (chỉ đọc) cho biết số chỗ còn lại của từng ngày khởi hành.
"""

import re
from datetime import date, timedelta

from django.db import IntegrityError, transaction
from rest_framework import serializers

from .models import LichKhoiHanh, LichTrinh, LuuTru, Tour, loai_ngay_cua


class LuuTruListSerializer(serializers.ListSerializer):
    def validate(self, attrs):
        nights = [item["dem_thu"] for item in attrs]
        seen = set()
        for night in nights:
            if night in seen:
                raise serializers.ValidationError(
                    f"Mỗi đêm chỉ được nhập một khách sạn (trùng đêm thứ {night})."
                )
            seen.add(night)
        lkh = self.context.get("lich_khoi_hanh")
        max_nights = lkh.tour.so_ngay - 1 if lkh else None
        if max_nights is not None and any(night > max_nights for night in nights):
            raise serializers.ValidationError(
                {"dem_thu": f"Không được vượt quá {max_nights} đêm của tour."}
            )
        return attrs


class LuuTruSerializer(serializers.ModelSerializer):
    dem_thu = serializers.IntegerField(min_value=1)

    class Meta:
        model = LuuTru
        fields = ["dem_thu", "ten_khach_san", "dia_chi", "so_dien_thoai", "ghi_chu"]
        list_serializer_class = LuuTruListSerializer


MAX_IMAGES = 10
MAX_IMAGE_LENGTH = 3_000_000  # ~2 MB ảnh sau khi mã hoá base64
SO_CHO_MAC_DINH = 30


class LichTrinhItemSerializer(serializers.Serializer):
    day = serializers.IntegerField(min_value=1)
    title = serializers.CharField(max_length=200)
    content = serializers.CharField(required=False, allow_blank=True)
    meals = serializers.CharField(max_length=50, required=False, allow_blank=True)


def tach_so_ngay_dem(text):
    """'5 ngày 4 đêm' -> (5, 4); '1 ngày' -> (1, 0). Sai định dạng -> ValidationError."""
    so = [int(x) for x in re.findall(r"\d+", text or "")]
    if not so or so[0] < 1:
        raise serializers.ValidationError("Nhập dạng 'X ngày Y đêm', ví dụ: 5 ngày 4 đêm.")
    so_ngay = so[0]
    so_dem = so[1] if len(so) > 1 else so_ngay - 1
    if not (so_ngay - 1 <= so_dem <= so_ngay):
        raise serializers.ValidationError("Số đêm phải bằng số ngày hoặc ít hơn 1 (VD: 5N4Đ).")
    return so_ngay, so_dem


class LichKhoiHanhSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source="ma_lkh", required=False)
    date = serializers.DateField(source="ngay_khoi_hanh", required=False)
    end_date = serializers.DateField(source="ngay_ket_thuc", read_only=True)
    price = serializers.IntegerField(source="gia_nguoi_lon", read_only=True)
    seats_total = serializers.IntegerField(source="tong_so_cho", read_only=True)
    seats_booked = serializers.IntegerField(source="so_cho_da_dat", read_only=True)
    seats_left = serializers.IntegerField(source="con_cho", read_only=True)
    status = serializers.CharField(source="trang_thai", read_only=True)
    # Đợt rơi vào dịp lễ, Tết -> phí huỷ theo chính sách LE_TET
    holiday = serializers.SerializerMethodField()
    loai_ngay = serializers.CharField(read_only=True)
    meeting_time = serializers.TimeField(
        source="gio_tap_trung", required=False, allow_null=True, format="%H:%M"
    )
    meeting_point = serializers.CharField(
        source="diem_tap_trung", required=False, allow_null=True, allow_blank=True
    )

    class Meta:
        model = LichKhoiHanh
        fields = [
            "id", "date", "end_date", "price",
            "seats_total", "seats_booked", "seats_left", "status", "holiday", "loai_ngay",
            "meeting_time", "meeting_point",
        ]

    def get_holiday(self, obj):
        return obj.loai_ngay == LichKhoiHanh.LoaiNgay.LE_TET


class TourSerializer(serializers.ModelSerializer):
    is_favorite = serializers.BooleanField(read_only=True, default=False)
    id = serializers.IntegerField(source="ma_tour", read_only=True)
    name = serializers.CharField(source="ten_tour", max_length=200)
    price = serializers.IntegerField(source="gia_co_ban")
    duration = serializers.CharField(max_length=50, write_only=True)  # "X ngày Y đêm"
    departure = serializers.CharField(source="diem_khoi_hanh", max_length=100)
    destination = serializers.CharField(
        source="diem_den", max_length=100, required=False, allow_blank=True
    )
    # Quốc gia: "Việt Nam" = tour trong nước. Bỏ trống -> "Việt Nam"
    country = serializers.CharField(
        source="quoc_gia", max_length=100, required=False, allow_blank=True
    )
    airline = serializers.CharField(
        source="phuong_tien", max_length=100, required=False, allow_blank=True, allow_null=True
    )
    description = serializers.CharField(
        source="mo_ta", required=False, allow_blank=True, allow_null=True
    )
    highlights = serializers.JSONField(source="diem_noi_bat", required=False)
    gallery = serializers.JSONField(source="thu_vien_anh", required=False)
    image = serializers.SerializerMethodField()
    status = serializers.ChoiceField(
        source="trang_thai", choices=Tour.TrangThai.choices, required=False
    )
    created_at = serializers.DateTimeField(source="ngay_tao", read_only=True)
    # Ngày khởi hành: danh sách "YYYY-MM-DD" (ghi), mỗi ngày = 1 dòng lich_khoi_hanh
    dates = serializers.ListField(
        child=serializers.CharField(), required=False, write_only=True
    )
    seats = serializers.IntegerField(
        write_only=True, required=False, min_value=1, max_value=500,
        help_text="Số chỗ cho các ngày khởi hành MỚI thêm (mặc định 30).",
    )
    departures = LichKhoiHanhSerializer(many=True, required=False, source="lich_khoi_hanh")
    includes = serializers.CharField(
        source="bao_gom", required=False, allow_blank=True, allow_null=True
    )
    excludes = serializers.CharField(
        source="khong_bao_gom", required=False, allow_blank=True, allow_null=True
    )
    what_to_bring = serializers.CharField(
        source="can_mang_theo", required=False, allow_blank=True, allow_null=True
    )
    notes = serializers.CharField(source="luu_y", required=False, allow_blank=True, allow_null=True)
    itinerary = LichTrinhItemSerializer(many=True, required=False, write_only=True)

    class Meta:
        model = Tour
        fields = [
            "id", "name", "price", "duration", "departure", "destination", "country", "airline",
            "description", "highlights", "dates", "seats", "departures", "gallery",
            "image", "status", "created_at", "includes", "excludes", "what_to_bring", "notes",
            "itinerary",
            "is_favorite",
        ]

    def validate_itinerary(self, value):
        rows = []
        days = set()
        for row in value:
            if row["day"] in days:
                raise serializers.ValidationError("Ngày trong lịch trình không được trùng.")
            days.add(row["day"])
            rows.append(row)
        return sorted(rows, key=lambda row: row["day"])

    def validate(self, attrs):
        attrs = super().validate(attrs)
        rows = attrs.get("itinerary")
        if rows:
            so_ngay = attrs["duration"][0] if "duration" in attrs else (
                self.instance.so_ngay if self.instance else None
            )
            if so_ngay and rows[-1]["day"] > so_ngay:
                loi = f"Tour chỉ có {so_ngay} ngày, lịch trình không được quá ngày {so_ngay}."
                raise serializers.ValidationError({"itinerary": loi})
        return attrs

    # ---------- đọc ra ----------
    def _lich_dang_mo(self, obj):
        return [lkh for lkh in obj.lich_khoi_hanh.all() if lkh.trang_thai != "DA_HUY"]

    def to_representation(self, obj):
        data = super().to_representation(obj)
        data["duration"] = f"{obj.so_ngay} ngày {obj.so_dem} đêm"
        data["dates"] = [lkh.ngay_khoi_hanh.isoformat() for lkh in self._lich_dang_mo(obj)]
        data["departures"] = LichKhoiHanhSerializer(self._lich_dang_mo(obj), many=True).data
        data["itinerary"] = [
            {"day": row.ngay_thu, "title": row.tieu_de, "content": row.noi_dung or "",
             "meals": row.bua_an or ""}
            for row in obj.lich_trinh.all()
        ]
        # điểm đánh giá: TourViewSet gắn sẵn bằng annotate (tạo mới tour thì chưa có -> null / 0)
        diem = getattr(obj, "diem_tb", None)
        data["rating"] = round(float(diem), 1) if diem is not None else None
        data["review_count"] = getattr(obj, "so_danh_gia", 0)
        return data

    def get_image(self, obj):
        return obj.thu_vien_anh[0] if obj.thu_vien_anh else obj.hinh_anh

    # ---------- kiểm tra dữ liệu vào ----------
    def validate_price(self, value):
        if value < 100_000:
            raise serializers.ValidationError("Giá tour tối thiểu là 100.000 Đ.")
        return value

    def validate_duration(self, value):
        return tach_so_ngay_dem(value)  # trả về (so_ngay, so_dem)

    def _string_list(self, value):
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise serializers.ValidationError("Phải là danh sách chuỗi.")
        return [v.strip() for v in value if v.strip()]

    def validate_highlights(self, value):
        return self._string_list(value)

    def validate_dates(self, value):
        value = self._string_list(value)
        ngay = []
        for d in value:
            try:
                ngay.append(date.fromisoformat(d))
            except ValueError:
                raise serializers.ValidationError(f"Ngày không hợp lệ: {d} (cần YYYY-MM-DD).")
        return sorted(set(ngay))

    def validate_gallery(self, value):
        value = self._string_list(value)
        if len(value) > MAX_IMAGES:
            raise serializers.ValidationError(f"Tối đa {MAX_IMAGES} ảnh.")
        for img in value:
            if not img.startswith(("http://", "https://", "/", "data:image/")):
                raise serializers.ValidationError("Ảnh phải là đường dẫn URL hoặc file ảnh.")
            if len(img) > MAX_IMAGE_LENGTH:
                raise serializers.ValidationError("Có ảnh quá lớn (tối đa ~2 MB).")
        return value

    # ---------- ghi vào CSDL ----------
    def _gan_truong(self, tour, data):
        if "duration" in data:
            tour.so_ngay, tour.so_dem = data.pop("duration")
        for field, value in data.items():
            setattr(tour, field, value)
        if not tour.diem_den:
            tour.diem_den = tour.ten_tour
        tour.quoc_gia = (tour.quoc_gia or "").strip() or Tour.TRONG_NUOC
        anh = tour.thu_vien_anh or []
        # hinh_anh (ảnh đại diện) chỉ lưu URL ngắn; ảnh base64 nằm trong thu_vien_anh
        tour.hinh_anh = anh[0] if anh and not anh[0].startswith("data:") else None

    def _luu_lich_trinh(self, tour, rows):
        if rows is None:
            return
        tour.lich_trinh.all().delete()
        LichTrinh.objects.bulk_create([
            LichTrinh(tour=tour, ngay_thu=row["day"], tieu_de=row["title"],
                      noi_dung=row.get("content") or None, bua_an=row.get("meals") or None)
            for row in rows
        ])

    def _cap_nhat_diem_tap_trung(self, tour, departures):
        """Ghi giờ/điểm tập trung. Đợt đã có -> theo id; đợt mới (chưa có id) -> theo ngày."""
        if departures is None:
            return
        for item in departures:
            ma_lkh = item.pop("ma_lkh", None)
            ngay = item.pop("ngay_khoi_hanh", None)
            if not item:
                continue
            qs = LichKhoiHanh.objects.filter(tour=tour)
            if ma_lkh is not None:
                qs = qs.filter(ma_lkh=ma_lkh)
            elif ngay is not None:
                qs = qs.filter(ngay_khoi_hanh=ngay).exclude(trang_thai="DA_HUY")
            else:
                raise serializers.ValidationError(
                    {"departures": "Mỗi đợt cần có id hoặc ngày khởi hành."}
                )
            if not qs.update(**item):
                raise serializers.ValidationError(
                    {"departures": f"Không tìm thấy đợt khởi hành {ma_lkh or ngay}."}
                )

    def _dong_bo_ngay(self, tour, ngay_moi, so_cho):
        """Thêm ngày mới, xoá ngày bị bỏ (nếu chưa ai đặt), cập nhật ngày kết thúc."""
        dang_mo = tour.lich_khoi_hanh.exclude(trang_thai="DA_HUY")
        hien_co = {lkh.ngay_khoi_hanh: lkh for lkh in dang_mo}
        if ngay_moi is not None:
            for ngay, lkh in hien_co.items():
                if ngay in ngay_moi:
                    continue
                if lkh.so_cho_da_dat > 0:
                    raise serializers.ValidationError(
                        {"dates": f"Ngày {ngay} đã có {lkh.so_cho_da_dat} khách đặt, không thể bỏ."}
                    )
                try:
                    with transaction.atomic():
                        lkh.delete()
                except IntegrityError:  # còn đơn (đã huỷ) trỏ tới -> chỉ đánh dấu huỷ
                    LichKhoiHanh.objects.filter(pk=lkh.pk).update(trang_thai="DA_HUY")
            for ngay in ngay_moi:
                if ngay not in hien_co:
                    ket_thuc = ngay + timedelta(days=tour.so_ngay - 1)
                    LichKhoiHanh.objects.create(
                        tour=tour,
                        ngay_khoi_hanh=ngay,
                        ngay_ket_thuc=ket_thuc,
                        gia_nguoi_lon=tour.gia_co_ban,
                        tong_so_cho=so_cho or SO_CHO_MAC_DINH,
                        loai_ngay=loai_ngay_cua(ngay, ket_thuc),  # chạm ngày lễ -> LE_TET
                    )
        # số ngày thay đổi -> tính lại ngày kết thúc (và loại ngày) cho các đợt còn mở.
        # Đợt đã có khách đặt thì giữ loại ngày cũ: không đổi chính sách huỷ khách đã nhận.
        for lkh in tour.lich_khoi_hanh.filter(trang_thai="MO_BAN"):
            ket_thuc = lkh.ngay_khoi_hanh + timedelta(days=tour.so_ngay - 1)
            loai = (
                lkh.loai_ngay if lkh.so_cho_da_dat
                else loai_ngay_cua(lkh.ngay_khoi_hanh, ket_thuc)
            )
            if lkh.ngay_ket_thuc != ket_thuc or lkh.loai_ngay != loai:
                lkh.ngay_ket_thuc = ket_thuc
                lkh.loai_ngay = loai
                lkh.save(update_fields=["ngay_ket_thuc", "loai_ngay"])

    @transaction.atomic
    def create(self, validated_data):
        itinerary = validated_data.pop("itinerary", None)
        departures = validated_data.pop("lich_khoi_hanh", None)
        ngay = validated_data.pop("dates", [])
        so_cho = validated_data.pop("seats", None)
        tour = Tour()
        self._gan_truong(tour, validated_data)
        tour.save()
        self._luu_lich_trinh(tour, itinerary)
        self._dong_bo_ngay(tour, ngay, so_cho)
        self._cap_nhat_diem_tap_trung(tour, departures)
        return tour

    @transaction.atomic
    def update(self, tour, validated_data):
        itinerary = validated_data.pop("itinerary", None)
        departures = validated_data.pop("lich_khoi_hanh", None)
        ngay = validated_data.pop("dates", None)
        so_cho = validated_data.pop("seats", None)
        self._gan_truong(tour, validated_data)
        tour.save()
        self._luu_lich_trinh(tour, itinerary)
        self._dong_bo_ngay(tour, ngay, so_cho)
        self._cap_nhat_diem_tap_trung(tour, departures)
        return tour


class TourListSerializer(TourSerializer):
    """Danh sách tour: bỏ gallery để response nhẹ, chỉ giữ ảnh đại diện."""

    class Meta(TourSerializer.Meta):
        fields = [f for f in TourSerializer.Meta.fields if f != "gallery"]
