from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Count, Prefetch, Q
from django.utils import timezone
from rest_framework import exceptions, generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import DaDangNhap, LaQuanTri, TokenTaiKhoan
from tours.models import LichKhoiHanh, NhanVien, PhanCong

from . import services, thong_ke, vnpay
from .models import ChinhSachHuy, DanhGia, DonDatTour, MaGiamGia, NhomTuoi
from .serializers import (
    DanhGiaSerializer,
    DatTourDayDuSerializer,
    DatTourSerializer,
    DonDatTourMaGiamGiaSerializer,
    DonDatTourSerializer,
    HuyDonSerializer,
    MaGiamGiaCongKhaiSerializer,
    MaGiamGiaSerializer,
    NhanVienSerializer,
    PhanCongSerializer,
    ThongKeSerializer,
    XacNhanHoanTienSerializer,
    XacNhanThanhToanSerializer,
)


class QuanLyNhanVienView(APIView):
    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap, LaQuanTri]

    def get(self, request):
        ngay_hom_nay = services.ngay_hom_nay_viet_nam()
        hien_chuyen_qua = request.query_params.get("all") == "1"
        assignments = PhanCong.objects.select_related(
            "lich_khoi_hanh__tour"
        ).order_by("lich_khoi_hanh__ngay_khoi_hanh", "ma_phan_cong")
        if not hien_chuyen_qua:
            assignments = assignments.filter(
                lich_khoi_hanh__ngay_ket_thuc__gte=ngay_hom_nay
            )
        staff = NhanVien.objects.annotate(
            so_chuyen_sap_toi=Count(
                "phan_cong",
                filter=Q(phan_cong__lich_khoi_hanh__ngay_ket_thuc__gte=ngay_hom_nay),
                distinct=True,
            )
        ).order_by("ten_nv", "ma_nv").prefetch_related(
            Prefetch("phan_cong", queryset=assignments, to_attr="phan_cong_hien_thi")
        )
        return Response(NhanVienSerializer(staff, many=True).data)

    def post(self, request):
        s = NhanVienSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return Response(NhanVienSerializer(s.save()).data, status=status.HTTP_201_CREATED)

    def patch(self, request, pk):
        nv = generics.get_object_or_404(NhanVien, pk=pk)
        s = NhanVienSerializer(nv, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        return Response(NhanVienSerializer(s.save()).data)


class PhanCongView(APIView):
    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap, LaQuanTri]

    def get(self, request, ma_lkh):
        lkh = generics.get_object_or_404(LichKhoiHanh, pk=ma_lkh)
        rows = PhanCong.objects.filter(lich_khoi_hanh=lkh).select_related("nhan_vien")
        return Response([
            {
                "ma_phan_cong": p.pk,
                "ma_nv": p.nhan_vien_id,
                "ten": p.nhan_vien.ten_nv,
                "vai_tro": p.vai_tro,
            }
            for p in rows
        ])

    def post(self, request, ma_lkh):
        lkh = generics.get_object_or_404(LichKhoiHanh, pk=ma_lkh)
        s = PhanCongSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        nv = generics.get_object_or_404(NhanVien, pk=s.validated_data["ma_nv"])
        if nv.trang_thai != NhanVien.TrangThai.DANG_LAM:
            return Response({"detail": "Không thể phân công nhân viên đã nghỉ việc."}, status=400)
        loi_trung = _kiem_tra_trung_lich_hdv(nv, lkh, s.validated_data["vai_tro"])
        if loi_trung:
            return Response({"detail": loi_trung}, status=400)
        try:
            with transaction.atomic():
                pc = PhanCong.objects.create(
                    lich_khoi_hanh=lkh,
                    nhan_vien=nv,
                    vai_tro=s.validated_data["vai_tro"],
                )
        except IntegrityError:
            return Response({"detail": "Nhân viên đã được phân công trong chuyến này."}, status=400)
        return Response({"ma_phan_cong": pc.pk, "ma_nv": nv.pk, "vai_tro": pc.vai_tro}, status=201)

    def delete(self, request, ma_lkh, ma_phan_cong):
        pc = generics.get_object_or_404(PhanCong, pk=ma_phan_cong, lich_khoi_hanh_id=ma_lkh)
        pc.delete()
        return Response(status=204)


def _kiem_tra_trung_lich_hdv(nv, lkh, vai_tro):
    """Hướng dẫn viên đi theo đoàn nên không thể có 2 chuyến trùng ngày.
    Chặn khi chuyến mới hoặc chuyến đang có của nhân viên là vai trò HDV.
    Giám sát / điều hành làm ở văn phòng nên được theo dõi nhiều chuyến cùng lúc."""
    HDV = PhanCong.VaiTro.HUONG_DAN_VIEN
    trung = (
        PhanCong.objects.filter(
            nhan_vien=nv,
            lich_khoi_hanh__ngay_khoi_hanh__lte=lkh.ngay_ket_thuc,
            lich_khoi_hanh__ngay_ket_thuc__gte=lkh.ngay_khoi_hanh,
        )
        .exclude(lich_khoi_hanh=lkh)
        .exclude(lich_khoi_hanh__trang_thai=LichKhoiHanh.TrangThai.DA_HUY)
        .select_related("lich_khoi_hanh__tour")
    )
    if vai_tro != HDV:
        trung = trung.filter(vai_tro=HDV)
    pc = trung.order_by("lich_khoi_hanh__ngay_khoi_hanh").first()
    if not pc:
        return None
    k = pc.lich_khoi_hanh
    return (
        f"{nv.ten_nv} đang là {pc.get_vai_tro_display().lower()} của tour "
        f"\"{k.tour.ten_tour}\" ({k.ngay_khoi_hanh:%d/%m}–{k.ngay_ket_thuc:%d/%m/%Y}), "
        "trùng ngày với chuyến này."
    )


class XacNhanHoanTienView(APIView):
    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap, LaQuanTri]

    def post(self, request, pk):
        s = XacNhanHoanTienSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        hoan = services.xac_nhan_da_hoan(pk, request.user, **s.validated_data)
        return Response(
            {
                "so_tien": int(hoan.so_tien),
                "trang_thai": hoan.trang_thai,
                "phuong_thuc": hoan.phuong_thuc,
                "ma_giao_dich": hoan.ma_giao_dich,
                "ngay_hoan": hoan.ngay_hoan,
            }
        )


class BaoGiaView(APIView):
    """POST /api/bookings/quote/ -> tính giá + kiểm tra chỗ, CHƯA lưu đơn. Ai cũng gọi được."""

    authentication_classes = [TokenTaiKhoan]
    permission_classes = []

    def post(self, request):
        services.huy_don_qua_han()  # nhả chỗ của đơn quá hạn trước khi tính số chỗ còn
        s = DatTourSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        lkh = services.lay_lich_mo_ban(s.validated_data["lich_khoi_hanh"])
        gia = services.bao_gia(lkh, s.validated_data["hanh_khach"])
        discount = services.tinh_tien_giam(
            s.validated_data.get("ma_giam_gia"), gia["tong_tien"],
            request.user if request.user.is_authenticated else None,
        ) if s.validated_data.get("ma_giam_gia") else 0
        fee_percent, fee = services.tinh_phi_theo_chinh_sach(
            lkh, gia["tong_tien"] - discount, timezone.localdate()
        )
        return Response({
            "lich_khoi_hanh": lkh.ma_lkh,
            "ten_tour": lkh.tour.ten_tour,
            "ngay_khoi_hanh": lkh.ngay_khoi_hanh,
            "gia_nguoi_lon": int(lkh.gia_nguoi_lon),
            "so_nguoi_lon": gia["so_nguoi_lon"],
            "so_tre_em": gia["so_tre_em"],
            "so_em_be": gia["so_em_be"],
            "so_cho_can": gia["so_cho_can"],
            "con_cho": lkh.con_cho,
            "du_cho": gia["so_cho_can"] <= lkh.con_cho,
            "tong_tien": int(gia["tong_tien"]),
            "so_tien_giam": int(discount),
            "tong_tien_sau_giam": int(gia["tong_tien"] - discount),
            "phi_huy_neu_huy_hom_nay": {
                "ty_le_phi": float(fee_percent), "phi_huy": int(fee),
            },
            "chi_tiet": [
                {"ho_ten": hk["ho_ten"], "tuoi": hk["tuoi"], "nhom": hk["nhom"].ten_nhom,
                 "don_gia": int(hk["don_gia"])}
                for hk in gia["chi_tiet"]
            ],
        })


class CancellationPolicyView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        result = {}
        for kind in ("THUONG", "LE_TET"):
            rows = ChinhSachHuy.objects.filter(loai_ngay=kind).order_by("-so_ngay_tu")
            result[kind] = [{
                "tu_ngay": row.so_ngay_tu,
                "den_ngay": row.so_ngay_den,
                "ty_le_phi": float(row.ty_le_phi),
            } for row in rows]
        return Response(result)


class MaGiamGiaDangCoView(APIView):
    """GET /api/coupons/available/ -> mã khách đang dùng được (trang xác nhận đặt tour)."""

    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap]

    def get(self, request):
        ds = services.ma_giam_gia_dang_co(request.user)
        return Response(MaGiamGiaCongKhaiSerializer(ds, many=True).data)


class MaGiamGiaListCreateView(generics.ListCreateAPIView):
    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap, LaQuanTri]
    queryset = MaGiamGia.objects.all().order_by("-ngay_tao")
    serializer_class = MaGiamGiaSerializer

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError as error:
            raise _loi_luu_ma_giam_gia(error) from error


class MaGiamGiaDetailView(generics.RetrieveUpdateAPIView):
    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap, LaQuanTri]
    queryset = MaGiamGia.objects.all()
    serializer_class = MaGiamGiaSerializer
    http_method_names = ["patch", "head", "options"]

    def perform_update(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError as error:
            raise _loi_luu_ma_giam_gia(error) from error


class MaGiamGiaOrdersView(APIView):
    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap, LaQuanTri]

    def get(self, request, pk):
        coupon = generics.get_object_or_404(MaGiamGia, pk=pk)
        orders = coupon.don_dat.select_related("tai_khoan").order_by(
            "-ngay_dat", "-ma_don"
        )
        return Response(DonDatTourMaGiamGiaSerializer(orders, many=True).data)


def _loi_luu_ma_giam_gia(error):
    message = str(error).lower()
    if "ma_giam_gia_ma_key" in message or "unique" in message:
        return exceptions.ValidationError({"ma": ["Mã giảm giá này đã tồn tại."]})
    return exceptions.ValidationError(
        {"detail": ["Dữ liệu mã giảm giá không hợp lệ."]}
    )


class NhomTuoiView(APIView):
    """GET /api/bookings/age-groups/ -> quy tắc nhóm tuổi (để trang đặt tour kiểm tra ngay
    khi khách chọn ngày sinh, dùng ĐÚNG số liệu trong bảng nhom_tuoi, không ghi cứng)."""

    authentication_classes = []
    permission_classes = []

    def get(self, request):
        return Response([
            {"ten_nhom": n.ten_nhom, "tuoi_tu": n.tuoi_tu, "tuoi_den": n.tuoi_den,
             "ty_le_gia": float(n.ty_le_gia), "chiem_cho": n.chiem_cho}
            for n in NhomTuoi.objects.all()
        ])


class DonCuaToiMixin:
    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap]
    serializer_class = DonDatTourSerializer

    def get_queryset(self):
        services.huy_don_qua_han()  # cập nhật trạng thái đơn quá hạn giữ chỗ
        qs = DonDatTour.objects.select_related(
            "lich_khoi_hanh__tour", "tai_khoan", "danh_gia", "ma_giam_gia"
        ).prefetch_related(
            "hanh_khach__nhom",
            "thanh_toan",
            "lich_khoi_hanh__luu_tru",
        )
        if self.request.user.vai_tro == "QUAN_TRI":
            return qs  # quản trị viên xem được mọi đơn
        return qs.filter(tai_khoan=self.request.user)


class DonDatTourListCreateView(DonCuaToiMixin, generics.ListAPIView):
    """GET /api/bookings/ -> đơn của tôi (admin: mọi đơn) · POST /api/bookings/ -> đặt tour.
    Lọc: ?trang_thai=CHO_THANH_TOAN  ·  tìm: ?q=<mã đơn | tên/email/SĐT liên hệ | tên tour>"""

    def get_queryset(self):
        qs = super().get_queryset()
        trang_thai = self.request.query_params.get("trang_thai")
        if trang_thai:
            qs = qs.filter(trang_thai=trang_thai)
        q = self.request.query_params.get("q", "").strip()
        if q.startswith("#"):  # "#12" -> chỉ tìm đúng mã đơn 12
            ma = q[1:].strip()
            qs = qs.filter(ma_don=int(ma)) if ma.isdigit() else qs.none()
        elif q:
            dk = (Q(ho_ten_lien_he__icontains=q) | Q(email_lien_he__icontains=q)
                  | Q(sdt_lien_he__icontains=q) | Q(lich_khoi_hanh__tour__ten_tour__icontains=q))
            if q.isdigit():
                dk |= Q(ma_don=int(q))
            qs = qs.filter(dk)
        return qs

    def post(self, request):
        s = DatTourDayDuSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        don = services.dat_tour(request.user, s.validated_data)
        don = self.get_queryset().get(pk=don.pk)
        return Response(DonDatTourSerializer(don).data, status=status.HTTP_201_CREATED)


class DonDatTourDetailView(DonCuaToiMixin, generics.RetrieveAPIView):
    """GET /api/bookings/<id>/ -> chi tiết 1 đơn (của tôi; admin xem mọi đơn)."""


class HuyDonView(DonCuaToiMixin, APIView):
    """GET  /api/bookings/<id>/cancel/ -> xem trước phí huỷ / tiền hoàn
    POST /api/bookings/<id>/cancel/ {"ly_do": "..."} -> huỷ đơn, trả chỗ"""

    def _phi(self, don):
        phi = services.tinh_phi_huy(don)
        return {
            "id": don.ma_don,
            "so_ngay_truoc_khoi_hanh": phi["so_ngay_truoc_khoi_hanh"],
            "da_thanh_toan": phi["da_thanh_toan"],
            "ty_le_phi": float(phi["ty_le_phi"]),
            "phi_huy": int(phi["phi_huy"]),
            "so_tien_hoan": int(phi["so_tien_hoan"]),
        }

    def get(self, request, pk):
        don = generics.get_object_or_404(self.get_queryset(), pk=pk)
        return Response(self._phi(don))

    def post(self, request, pk):
        don = generics.get_object_or_404(self.get_queryset(), pk=pk)  # chỉ đơn của mình
        s = HuyDonSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.huy_don(don.pk, s.validated_data.get("ly_do"))
        don = self.get_queryset().get(pk=don.pk)
        return Response(DonDatTourSerializer(don).data)


def _return_url(request):
    """Trang React nhận kết quả: lấy theo địa chỉ frontend đang gọi (localhost hoặc Vercel)
    nếu địa chỉ đó nằm trong CORS_ALLOWED_ORIGINS; nếu không thì dùng VNPAY_RETURN_URL."""
    origin = request.headers.get("Origin", "")
    if origin in settings.CORS_ALLOWED_ORIGINS:
        return f"{origin}/payment/vnpay-return"
    return settings.VNPAY_RETURN_URL


def _ip(request):
    xff = request.headers.get("X-Forwarded-For", "")  # Render đứng sau proxy
    return xff.split(",")[0].strip() if xff else request.META.get("REMOTE_ADDR")


class ThanhToanVNPayView(DonCuaToiMixin, APIView):
    """POST /api/bookings/<id>/vnpay/ -> {"payment_url": "..."}: trình duyệt chuyển sang VNPay."""

    def post(self, request, pk):
        don = generics.get_object_or_404(self.get_queryset(), pk=pk)  # chỉ đơn của mình
        tt, url = vnpay.tao_url_thanh_toan(don, _ip(request), _return_url(request))
        return Response({"payment_url": url, "ma_giao_dich": tt.ma_giao_dich})


class VNPayReturnView(APIView):
    """GET /api/bookings/vnpay/return/?vnp_...  (trang React gửi lại tham số VNPay trả về)."""

    authentication_classes = []
    permission_classes = []

    def get(self, request):
        params = request.query_params.dict()
        rsp, _, tt = vnpay.xu_ly_ket_qua(params)
        ma = params.get("vnp_ResponseCode", "")
        if rsp in ("97", "01", "04") or tt is None:
            return Response({"hop_le": False, "thanh_cong": False,
                             "thong_bao": "Kết quả thanh toán không hợp lệ."},
                            status=status.HTTP_400_BAD_REQUEST)
        thanh_cong = tt.trang_thai == tt.TrangThai.THANH_CONG
        return Response({
            "hop_le": True,
            "thanh_cong": thanh_cong,
            "ma_phan_hoi": tt.ma_phan_hoi or ma,
            "thong_bao": vnpay.THONG_BAO_LOI.get(
                tt.ma_phan_hoi or ma, "Thanh toán không thành công."
            ),
            "ma_don": tt.don_id,
            "trang_thai_don": tt.don.trang_thai,
            "so_tien": int(tt.so_tien),
        })


class VNPayIPNView(APIView):
    """GET /api/bookings/vnpay/ipn/?vnp_...
    Máy chủ VNPay gọi thẳng vào đây (khai báo URL này trên cổng quản lý VNPay)."""

    authentication_classes = []
    permission_classes = []

    def get(self, request):
        try:
            rsp, msg, _ = vnpay.xu_ly_ket_qua(request.query_params.dict())
        except Exception:  # VNPay chỉ cần mã phản hồi, không cần chi tiết lỗi
            rsp, msg = "99", "Unknown error"
        return Response({"RspCode": rsp, "Message": msg})


class XacNhanThanhToanView(DonCuaToiMixin, APIView):
    """POST /api/bookings/<id>/confirm-payment/ {"ma_giao_dich": "..."} (admin):
    đã thu tiền chuyển khoản / tại văn phòng -> đơn DA_XAC_NHAN."""

    permission_classes = [DaDangNhap, LaQuanTri]

    def post(self, request, pk):
        don = generics.get_object_or_404(self.get_queryset(), pk=pk)
        s = XacNhanThanhToanSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.xac_nhan_thanh_toan(don.pk, s.validated_data.get("ma_giao_dich"))
        return Response(DonDatTourSerializer(self.get_queryset().get(pk=pk)).data)


class HoanThanhDonView(DonCuaToiMixin, APIView):
    """POST /api/bookings/<id>/complete/ (admin): tour đã đi xong -> HOAN_THANH."""

    permission_classes = [DaDangNhap, LaQuanTri]

    def post(self, request, pk):
        don = generics.get_object_or_404(self.get_queryset(), pk=pk)
        services.hoan_thanh_don(don.pk)
        return Response(DonDatTourSerializer(self.get_queryset().get(pk=pk)).data)


class ThongKeView(APIView):
    """GET /api/bookings/stats/?tu=2026-01-01&den=2026-12-31 (admin).
    Không truyền tu/den -> 12 tháng gần nhất."""

    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap, LaQuanTri]

    def get(self, request):
        services.huy_don_qua_han()
        s = ThongKeSerializer(data=request.query_params)
        s.is_valid(raise_exception=True)
        tu_md, den_md = thong_ke.khoang_mac_dinh()
        tu = s.validated_data.get("tu") or tu_md
        den = s.validated_data.get("den") or den_md
        if tu > den:
            raise exceptions.ValidationError({"tu": "Ngày bắt đầu phải trước ngày kết thúc."})
        return Response(thong_ke.thong_ke(tu, den))


class DanhGiaView(DonCuaToiMixin, APIView):
    """POST   /api/bookings/<id>/review/ {"so_sao": 5, "noi_dung": "..."} -> khách đánh giá
    DELETE /api/bookings/<id>/review/ -> admin gỡ đánh giá không phù hợp"""

    def post(self, request, pk):
        don = generics.get_object_or_404(self.get_queryset(), pk=pk)
        if don.tai_khoan_id != request.user.pk:  # admin xem được mọi đơn nhưng không đánh giá hộ
            raise exceptions.PermissionDenied("Chỉ khách đã đặt đơn mới được đánh giá.")
        s = DanhGiaSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        v = s.validated_data
        dg = services.danh_gia_don(don, v["so_sao"], v.get("noi_dung"))
        return Response(DanhGiaSerializer(dg).data, status=status.HTTP_201_CREATED)

    def delete(self, request, pk):
        LaQuanTri().has_permission(request, self)
        don = generics.get_object_or_404(self.get_queryset(), pk=pk)
        DanhGia.objects.filter(don=don).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
