from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from rest_framework import status, viewsets
from rest_framework.response import Response

from accounts.authentication import LaQuanTriHoacChiDoc, TokenTaiKhoan
from bookings.services import huy_don_qua_han

from .models import Tour
from .serializers import TourListSerializer, TourSerializer


class TourViewSet(viewsets.ModelViewSet):
    """Ai cũng XEM được tour; chỉ tài khoản QUAN_TRI (có token) được thêm / sửa / xoá."""

    queryset = Tour.objects.prefetch_related("lich_khoi_hanh")
    serializer_class = TourSerializer
    authentication_classes = [TokenTaiKhoan]
    permission_classes = [LaQuanTriHoacChiDoc]

    def get_queryset(self):
        huy_don_qua_han()  # nhả chỗ của các đơn quá hạn giữ chỗ -> số chỗ hiển thị luôn đúng
        return super().get_queryset()

    def get_serializer_class(self):
        if self.action == "list":
            return TourListSerializer
        return TourSerializer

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
