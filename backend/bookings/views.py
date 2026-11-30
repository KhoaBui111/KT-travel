from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import DaDangNhap, TokenTaiKhoan

from . import services
from .models import DonDatTour
from .serializers import (
    DatTourDayDuSerializer,
    DatTourSerializer,
    DonDatTourSerializer,
    HuyDonSerializer,
)


class BaoGiaView(APIView):
    """POST /api/bookings/quote/ -> tính giá + kiểm tra chỗ, CHƯA lưu đơn. Ai cũng gọi được."""

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        services.huy_don_qua_han()  # nhả chỗ của đơn quá hạn trước khi tính số chỗ còn
        s = DatTourSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        lkh = services.lay_lich_mo_ban(s.validated_data["lich_khoi_hanh"])
        gia = services.bao_gia(lkh, s.validated_data["hanh_khach"])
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
            "chi_tiet": [
                {"ho_ten": hk["ho_ten"], "tuoi": hk["tuoi"], "nhom": hk["nhom"].ten_nhom,
                 "don_gia": int(hk["don_gia"])}
                for hk in gia["chi_tiet"]
            ],
        })


class DonCuaToiMixin:
    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap]
    serializer_class = DonDatTourSerializer

    def get_queryset(self):
        services.huy_don_qua_han()  # cập nhật trạng thái đơn quá hạn giữ chỗ
        qs = DonDatTour.objects.select_related("lich_khoi_hanh__tour").prefetch_related(
            "hanh_khach__nhom"
        )
        if self.request.user.vai_tro == "QUAN_TRI":
            return qs  # quản trị viên xem được mọi đơn
        return qs.filter(tai_khoan=self.request.user)


class DonDatTourListCreateView(DonCuaToiMixin, generics.ListAPIView):
    """GET /api/bookings/ -> đơn của tôi · POST /api/bookings/ -> đặt tour (cần đăng nhập)."""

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
