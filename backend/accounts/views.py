import secrets
import string

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db.models import Count, Q
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import DaDangNhap, LaQuanTri, TokenTaiKhoan
from .models import TaiKhoan
from .serializers import (
    DangKySerializer,
    DangNhapGoogleSerializer,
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
    """PATCH  /api/auth/users/<id>/ {"vai_tro": "QUAN_TRI"} hoặc {"trang_thai": "BI_KHOA"} (admin).
           Khoá tài khoản -> token cũ của người đó bị từ chối ngay ở lần gọi API kế tiếp.
    DELETE /api/auth/users/<id>/ {"xac_nhan": "<email của tài khoản>"} (admin): XOÁ VĨNH VIỄN.
           Chỉ xoá được tài khoản khách CHƯA có đơn nào (giữ nguyên lịch sử giao dịch, doanh thu).
    """

    http_method_names = ["patch", "delete"]

    def delete(self, request, *args, **kwargs):
        return self.destroy(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        tk = self.get_object()
        if tk.pk == request.user.pk:
            loi = "Không thể tự xoá tài khoản của chính mình."
        elif tk.vai_tro == TaiKhoan.VaiTro.QUAN_TRI:
            loi = "Không xoá trực tiếp tài khoản quản trị viên. Hãy hạ quyền trước."
        elif tk.so_don:
            loi = (f"Tài khoản có {tk.so_don} đơn đặt tour nên không thể xoá vĩnh viễn "
                   "(cần giữ lịch sử giao dịch, doanh thu). Hãy dùng chức năng Khoá.")
        elif (request.data.get("xac_nhan") or "").strip().lower() != tk.email.lower():
            loi = "Email xác nhận không khớp. Gõ đúng email của tài khoản để xoá."
        else:
            loi = None
        if loi:
            return Response({"detail": loi}, status=status.HTTP_400_BAD_REQUEST)
        email = tk.email
        tk.delete()  # CSDL vẫn chặn (ON DELETE RESTRICT) nếu lỡ có đơn -> không mất dữ liệu
        return Response({"detail": f"Đã xoá vĩnh viễn tài khoản {email}."})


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


# ---------------------------------------------------------------------------
# Đăng nhập bằng Google (Google Identity Services)


def xac_minh_google(credential):
    """Kiểm tra ID token với khoá công khai của Google: đúng chữ ký, chưa hết hạn,
    cấp cho đúng Client ID của mình. Trả về dict thông tin (email, name, ...)."""
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    return id_token.verify_oauth2_token(
        credential, google_requests.Request(), settings.GOOGLE_CLIENT_ID
    )


class DangNhapGoogleView(APIView):
    """POST /api/auth/google/ {"credential": "<ID token Google>"} -> {token, tai_khoan}
    giống hệt đăng nhập thường. Email chưa có -> tự tạo tài khoản khách hàng."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        if not settings.GOOGLE_CLIENT_ID:
            return Response({"detail": "Máy chủ chưa cấu hình đăng nhập Google."},
                            status=status.HTTP_400_BAD_REQUEST)
        s = DangNhapGoogleSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        from google.auth import exceptions as google_exc

        try:
            info = xac_minh_google(s.validated_data["credential"])
        except google_exc.TransportError:  # máy chủ không tải được khoá công khai của Google
            return Response({"detail": "Không kết nối được Google, vui lòng thử lại sau."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except (ValueError, google_exc.GoogleAuthError):
            # sai chữ ký / hết hạn / không cấp cho website này / token hỏng
            return Response({"detail": "Đăng nhập Google không hợp lệ, vui lòng thử lại."},
                            status=status.HTTP_400_BAD_REQUEST)
        if not info.get("email") or not info.get("email_verified"):
            return Response({"detail": "Tài khoản Google chưa xác minh email."},
                            status=status.HTTP_400_BAD_REQUEST)

        email = info["email"].strip().lower()
        tai_khoan = TaiKhoan.objects.filter(email__iexact=email).first()
        if tai_khoan is None:
            tai_khoan = TaiKhoan.objects.create(
                email=email,
                ho_ten=(info.get("name") or email.split("@")[0])[:100],
                # không có mật khẩu: chuỗi "!..." không bao giờ khớp -> chỉ vào được bằng Google
                # (muốn đăng nhập bằng mật khẩu thì nhờ admin "Cấp MK tạm")
                mat_khau=make_password(None),
            )
        if tai_khoan.trang_thai != TaiKhoan.TrangThai.HOAT_DONG:
            return Response({"detail": "Tài khoản đã bị khóa. Vui lòng liên hệ quản trị viên."},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response({
            "token": tao_token(tai_khoan),
            "tai_khoan": ThongTinTaiKhoanSerializer(tai_khoan).data,
        })
