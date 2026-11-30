from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import DaDangNhap, TokenTaiKhoan
from .serializers import (
    DangKySerializer,
    DangNhapSerializer,
    DoiMatKhauSerializer,
    ThongTinTaiKhoanSerializer,
)
from .token import tao_token


class DangKyView(generics.CreateAPIView):
    """POST /api/auth/register/  -> tạo tài khoản khách hàng mới."""

    serializer_class = DangKySerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []  # không cần đăng nhập, không kiểm tra CSRF phiên


class DangNhapView(APIView):
    """POST /api/auth/login/  -> kiểm tra email + mật khẩu, trả token."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = DangNhapSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tai_khoan = serializer.validated_data["tai_khoan"]
        return Response(
            {
                "token": tao_token(tai_khoan),
                "tai_khoan": ThongTinTaiKhoanSerializer(tai_khoan).data,
            },
            status=status.HTTP_200_OK,
        )


class ToiView(APIView):
    """GET /api/auth/me/  (gửi kèm Authorization: Bearer <token>) -> thông tin của tôi."""

    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap]

    def get(self, request):
        return Response(ThongTinTaiKhoanSerializer(request.user).data)


class DoiMatKhauView(APIView):
    """POST /api/auth/change-password/  (cần token) -> đổi mật khẩu của chính mình."""

    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap]

    def post(self, request):
        serializer = DoiMatKhauSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        tai_khoan = request.user
        tai_khoan.set_mat_khau(serializer.validated_data["mat_khau_moi"])
        tai_khoan.save(update_fields=["mat_khau"])
        return Response({"detail": "Đổi mật khẩu thành công."})
