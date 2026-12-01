import secrets
import string

from django.db.models import Count, Q
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import DaDangNhap, LaQuanTri, TokenTaiKhoan
from .models import TaiKhoan
from .serializers import (
    DangKySerializer,
    DangNhapSerializer,
    DoiMatKhauSerializer,
    QuanLyTaiKhoanSerializer,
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


# ---------------------------------------------------------------------------
# Quản trị viên quản lý tài khoản


class QuanLyTaiKhoanMixin:
    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap, LaQuanTri]
    serializer_class = QuanLyTaiKhoanSerializer

    def get_queryset(self):
        return TaiKhoan.objects.annotate(so_don=Count("don_dat"))


class DanhSachTaiKhoanView(QuanLyTaiKhoanMixin, generics.ListAPIView):
    """GET /api/auth/users/?q=..&vai_tro=..&trang_thai=.. (admin)"""

    def get_queryset(self):
        qs = super().get_queryset()
        p = self.request.query_params
        if p.get("vai_tro"):
            qs = qs.filter(vai_tro=p["vai_tro"])
        if p.get("trang_thai"):
            qs = qs.filter(trang_thai=p["trang_thai"])
        q = p.get("q", "").strip()
        if q:
            qs = qs.filter(Q(email__icontains=q) | Q(ho_ten__icontains=q)
                           | Q(so_dien_thoai__icontains=q))
        return qs


class SuaTaiKhoanView(QuanLyTaiKhoanMixin, generics.UpdateAPIView):
    """PATCH /api/auth/users/<id>/ {"vai_tro": "QUAN_TRI"} hoặc {"trang_thai": "BI_KHOA"} (admin).
    Khoá tài khoản -> token cũ của người đó bị từ chối ngay ở lần gọi API kế tiếp."""

    http_method_names = ["patch"]


def tao_mat_khau_tam(do_dai=12):
    """Mật khẩu tạm ngẫu nhiên (thư viện secrets an toàn cho mật mã), đủ chữ hoa/thường/số."""
    ky_tu = string.ascii_letters + string.digits
    while True:
        mk = "".join(secrets.choice(ky_tu) for _ in range(do_dai))
        if any(c.isupper() for c in mk) and any(c.islower() for c in mk) \
                and any(c.isdigit() for c in mk):
            return mk


class DatLaiMatKhauView(QuanLyTaiKhoanMixin, APIView):
    """POST /api/auth/users/<id>/reset-password/ (admin) -> cấp mật khẩu tạm, chỉ hiện 1 lần.
    Admin báo cho khách qua kênh riêng; khách đăng nhập rồi tự đổi mật khẩu."""

    def post(self, request, pk):
        tk = generics.get_object_or_404(self.get_queryset(), pk=pk)
        mk = tao_mat_khau_tam()
        tk.set_mat_khau(mk)  # chỉ lưu bản băm vào CSDL
        tk.save(update_fields=["mat_khau"])
        return Response({"mat_khau_tam": mk, "detail": f"Đã đặt lại mật khẩu cho {tk.email}."})
