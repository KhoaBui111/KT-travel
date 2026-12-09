from django.db import IntegrityError, transaction
from django.db.models import Avg, BooleanField, Count, Exists, OuterRef, ProtectedError, Value
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import (
    DaDangNhap,
    LaQuanTri,
    LaQuanTriHoacChiDoc,
    TokenTaiKhoan,
)
from bookings.models import DanhGia
from bookings.serializers import DanhGiaCongKhaiSerializer
from bookings.services import huy_don_qua_han

from .models import LichKhoiHanh, LuuTru, Tour, TourYeuThich
from .serializers import LuuTruSerializer, TourListSerializer, TourSerializer


class LuuTruChuyenDiView(APIView):
    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap, LaQuanTri]

    def get(self, request, ma_lkh):
        lkh = generics.get_object_or_404(LichKhoiHanh, pk=ma_lkh)
        rows = lkh.luu_tru.all()
        return Response(LuuTruSerializer(rows, many=True).data)

    def put(self, request, ma_lkh):
        lkh = generics.get_object_or_404(
            LichKhoiHanh.objects.select_related("tour"), pk=ma_lkh
        )
        serializer = LuuTruSerializer(
            data=request.data,
            many=True,
            context={"lich_khoi_hanh": lkh},
        )
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            LuuTru.objects.filter(lich_khoi_hanh=lkh).delete()
            LuuTru.objects.bulk_create([
                LuuTru(lich_khoi_hanh=lkh, **item)
                for item in serializer.validated_data
            ])
        return Response(LuuTruSerializer(lkh.luu_tru.all(), many=True).data)


class TourViewSet(viewsets.ModelViewSet):
    """Ai cũng XEM được tour; chỉ tài khoản QUAN_TRI (có token) được thêm / sửa / xoá."""

    queryset = Tour.objects.prefetch_related("lich_khoi_hanh", "lich_trinh")
    serializer_class = TourSerializer
    authentication_classes = [TokenTaiKhoan]
    permission_classes = [LaQuanTriHoacChiDoc]

    def get_queryset(self):
        huy_don_qua_han()  # nhả chỗ của các đơn quá hạn giữ chỗ -> số chỗ hiển thị luôn đúng
        qs = super().get_queryset().annotate(
            diem_tb=Avg("lich_khoi_hanh__don_dat__danh_gia__so_sao"),
            so_danh_gia=Count("lich_khoi_hanh__don_dat__danh_gia", distinct=True),
        ).order_by("-ngay_tao", "-ma_tour")
        user = self.request.user
        if user.is_authenticated:
            favorites = TourYeuThich.objects.filter(tour_id=OuterRef("pk"), tai_khoan=user)
            qs = qs.annotate(is_favorite=Exists(favorites))
        else:
            qs = qs.annotate(is_favorite=Value(False, output_field=BooleanField()))
        if self.action == "favorites":
            return qs.filter(is_favorite=True)
        # Danh sách công khai chỉ có tour ĐANG BÁN. Trang admin gọi ?tat_ca=1 (kèm token
        # QUAN_TRI) để thấy cả tour NGỪNG BÁN. Xem chi tiết 1 tour thì vẫn mở được
        # (khách xem lại tour cũ trong lịch sử đơn), còn đặt tour đã bị chặn ở services.
        if self.action == "list" and not self._la_quan_tri_xem_tat_ca():
            qs = qs.filter(trang_thai=Tour.TrangThai.DANG_BAN)
        return qs

    def get_permissions(self):
        if self.action in {"favorites", "favorite"}:
            return [DaDangNhap()]
        return super().get_permissions()

    def _khach_hang_only(self, request):
        return getattr(request.user, "vai_tro", None) == "KHACH_HANG"

    def _la_quan_tri_xem_tat_ca(self):
        return (
            self.request.query_params.get("tat_ca") == "1"
            and getattr(self.request.user, "vai_tro", None) == "QUAN_TRI"
        )

    def get_serializer_class(self):
        if self.action in {"list", "favorites"}:
            return TourListSerializer
        return TourSerializer

    @action(detail=False, methods=["get"])
    def favorites(self, request):
        if not self._khach_hang_only(request):
            return Response(
                {"detail": "Chỉ khách hàng mới dùng được danh sách yêu thích."}, status=403
            )
        return Response(self.get_serializer(self.get_queryset(), many=True).data)

    @action(detail=True, methods=["post", "delete"])
    def favorite(self, request, pk=None):
        if not self._khach_hang_only(request):
            return Response(
                {"detail": "Chỉ khách hàng mới dùng được danh sách yêu thích."}, status=403
            )
        tour = self.get_object()
        qs = TourYeuThich.objects.filter(tai_khoan=request.user, tour=tour)
        if request.method == "DELETE":
            qs.delete()
            return Response(status=204)
        _, created = TourYeuThich.objects.get_or_create(tai_khoan=request.user, tour=tour)
        return Response({"is_favorite": True}, status=201 if created else 200)

    @action(detail=True, methods=["get"])
    def reviews(self, request, pk=None):
        """GET /api/tours/<id>/reviews/ -> đánh giá của khách đã đi tour này (công khai)."""
        tour = self.get_object()
        ds = DanhGia.objects.filter(don__lich_khoi_hanh__tour=tour).select_related(
            "don__tai_khoan", "don__lich_khoi_hanh"
        )
        so_sao = {i: 0 for i in range(1, 6)}
        for dg in ds:
            so_sao[dg.so_sao] += 1
        return Response({
            "rating": round(float(tour.diem_tb), 1) if tour.diem_tb is not None else None,
            "review_count": tour.so_danh_gia,
            "so_sao": so_sao,  # phân bố: {5: 3, 4: 1, ...}
            "results": DanhGiaCongKhaiSerializer(ds, many=True).data,
        })

    def destroy(self, request, *args, **kwargs):
        tour = self.get_object()
        if tour.lich_khoi_hanh.filter(so_cho_da_dat__gt=0).exists():
            return Response(
                {"detail": "Tour đã có khách đặt, không thể xoá. Hãy chuyển sang Ngừng bán."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            with transaction.atomic():
                tour.lich_khoi_hanh.all().delete()
                tour.delete()
        except (IntegrityError, ProtectedError):
            return Response(
                {"detail": "Tour còn dữ liệu liên quan (đơn đặt, đánh giá...), không thể xoá."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
