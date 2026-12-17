import logging
import secrets
import string

from django.conf import settings
from django.contrib.auth.hashers import is_password_usable, make_password
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import exceptions, generics, permissions, status
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from .authentication import DaDangNhap, LaQuanTri, TokenTaiKhoan
from .email_logging import log_email_failure
from .models import TaiKhoan, YeuCauMatKhau
from .password_reset import doc_token_dat_lai, gui_email_dat_lai, tao_token_dat_lai
from .serializers import (
    DangKySerializer,
    DangNhapGoogleSerializer,
    DangNhapSerializer,
    DoiMatKhauSerializer,
    MatKhauMoiAdminSerializer,
    QuanLyTaiKhoanSerializer,
    ThongTinTaiKhoanSerializer,
    TuChoiYeuCauMatKhauSerializer,
    XacNhanDatLaiMatKhauSerializer,
    YeuCauMatKhauAdminSerializer,
    YeuCauMatKhauSerializer,
)
from .token import dau_van_tay_mat_khau, tao_token

logger = logging.getLogger(__name__)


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


class PasswordResetThrottle(AnonRateThrottle):
    scope = "password_reset"


class PasswordResetView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [PasswordResetThrottle]

    def throttled(self, request, wait):
        phut = max(1, int((wait or 60) + 59) // 60)
        raise exceptions.Throttled(
            detail=f"Bạn đã gửi quá nhiều yêu cầu. Vui lòng thử lại sau khoảng {phut} phút."
        )
    detail = (
        "Đã gửi yêu cầu. Nếu email có tài khoản, link đặt lại mật khẩu đã được gửi vào email "
        "(hiệu lực 30 phút). Nếu không nhận được, quản trị viên sẽ liên hệ qua số điện thoại."
    )

    def post(self, request):
        serializer = YeuCauMatKhauSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        tai_khoan = TaiKhoan.objects.filter(email__iexact=data["email"]).first()
        with transaction.atomic():
            request_row = YeuCauMatKhau.objects.filter(
                email__iexact=data["email"],
                trang_thai=YeuCauMatKhau.TrangThai.CHO_XU_LY,
            ).first()
            values = {
                **data,
                "tai_khoan": tai_khoan,
            }
            if request_row:
                for field, value in values.items():
                    setattr(request_row, field, value)
                request_row.save(update_fields=list(values))
            else:
                YeuCauMatKhau.objects.create(**values)
        self._gui_link_qua_email(tai_khoan)
        return Response({"detail": self.detail}, status=status.HTTP_200_OK)

    @staticmethod
    def _gui_link_qua_email(tai_khoan):
        """Gửi link đặt lại mật khẩu bằng chính Django (send mail qua SMTP đã cấu hình).
        Không có SMTP (backend console) hoặc gửi lỗi -> bỏ qua, yêu cầu vẫn nằm chờ admin."""
        if tai_khoan is None or tai_khoan.trang_thai != TaiKhoan.TrangThai.HOAT_DONG:
            return
        if settings.EMAIL_BACKEND.endswith("console.EmailBackend"):
            return
        token = tao_token_dat_lai(tai_khoan)
        try:
            gui_email_dat_lai(tai_khoan, token)
        except Exception as loi:  # noqa: BLE001 - email lỗi không được làm hỏng yêu cầu
            log_email_failure(
                logger,
                "Không gửi được email đặt lại mật khẩu",
                loi,
                context=f" cho #{tai_khoan.pk}",
                sensitive_values=(token,),
            )


class PasswordResetConfirmView(APIView):
    """POST /api/auth/password-reset/confirm/ {token, mat_khau_moi}: mật khẩu mới từ link email."""

    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    loi_link = "Link đặt lại mật khẩu không hợp lệ hoặc đã hết hạn."

    def post(self, request):
        serializer = XacNhanDatLaiMatKhauSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        du_lieu = doc_token_dat_lai(serializer.validated_data["token"])
        if not isinstance(du_lieu, dict) or not isinstance(du_lieu.get("ma_tk"), int):
            return Response({"detail": self.loi_link}, status=status.HTTP_400_BAD_REQUEST)
        tai_khoan = TaiKhoan.objects.filter(
            pk=du_lieu["ma_tk"], trang_thai=TaiKhoan.TrangThai.HOAT_DONG
        ).first()
        # Link chỉ dùng 1 lần: đổi mật khẩu xong thì "dấu vân tay" mật khẩu khác đi
        if tai_khoan is None or du_lieu.get("mat_khau_dau_van_tay") != dau_van_tay_mat_khau(
            tai_khoan.mat_khau
        ):
            return Response({"detail": self.loi_link}, status=status.HTTP_400_BAD_REQUEST)
        serializer.kiem_tra_mat_khau_moi()
        with transaction.atomic():
            tai_khoan.set_mat_khau(serializer.validated_data["mat_khau_moi"])
            tai_khoan.dung_mk_tam = False
            tai_khoan.save(update_fields=["mat_khau", "dung_mk_tam"])
            YeuCauMatKhau.objects.filter(
                tai_khoan=tai_khoan, trang_thai=YeuCauMatKhau.TrangThai.CHO_XU_LY
            ).update(
                trang_thai=YeuCauMatKhau.TrangThai.DA_XU_LY,
                ngay_xu_ly=timezone.now(),
                ghi_chu_admin="Khách tự đặt lại mật khẩu qua link email.",
            )
        return Response({"detail": "Mật khẩu đã được đặt lại. Vui lòng đăng nhập lại."})


# Tài khoản đã huỷ nhưng còn đơn cũ -> ẩn danh hoá với email dạng này (đuôi .invalid không bao
# giờ là email thật). Danh sách tài khoản của admin bỏ qua các email này.
DUOI_EMAIL_DA_HUY = "@kttravel.invalid"


class ToiView(APIView):
    """GET    /api/auth/me/  (gửi kèm Authorization: Bearer <token>) -> thông tin của tôi.
    DELETE /api/auth/me/ {"xac_nhan": "<mật khẩu>"} -> khách tự HUỶ TÀI KHOẢN.
           Tài khoản chỉ đăng nhập Google (không có mật khẩu) thì xac_nhan = email.
      - Còn đơn CHO_THANH_TOAN / DA_XAC_NHAN -> từ chối (phải huỷ hoặc đi xong trước)
      - Chưa từng có đơn -> xoá hẳn khỏi CSDL
      - Chỉ có đơn cũ (HOAN_THANH / DA_HUY) -> ẩn danh hoá + khoá vĩnh viễn, giữ đơn để
        đối soát doanh thu (CSDL không cho xoá tài khoản còn đơn: ON DELETE RESTRICT)
    """

    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap]

    def get(self, request):
        return Response(ThongTinTaiKhoanSerializer(request.user).data)

    @transaction.atomic
    def delete(self, request):
        tk = TaiKhoan.objects.select_for_update().get(pk=request.user.pk)
        xac_nhan = request.data.get("xac_nhan") or ""
        if tk.vai_tro == TaiKhoan.VaiTro.QUAN_TRI:
            return Response({"detail": "Tài khoản quản trị không tự huỷ được. "
                                       "Nhờ quản trị viên khác hạ quyền trước."},
                            status=status.HTTP_400_BAD_REQUEST)
        if is_password_usable(tk.mat_khau):
            dung = tk.kiem_tra_mat_khau(xac_nhan)
            loi = "Mật khẩu không đúng."
        else:  # tạo bằng Google, chưa có mật khẩu
            dung = xac_nhan.strip().lower() == tk.email.lower()
            loi = "Email xác nhận không khớp."
        if not dung:
            return Response({"detail": loi}, status=status.HTTP_400_BAD_REQUEST)

        don = tk.don_dat.all()
        dang_mo = don.filter(trang_thai__in=["CHO_THANH_TOAN", "DA_XAC_NHAN"]).count()
        if dang_mo:
            return Response({"detail": (
                f"Bạn còn {dang_mo} đơn đang chờ thanh toán hoặc chưa đi. "
                "Hãy huỷ các đơn đó (hoặc đợi chuyến đi hoàn thành) rồi mới huỷ tài khoản.")},
                status=status.HTTP_400_BAD_REQUEST)

        if not don.exists():
            tk.delete()
            return Response({"detail": "Tài khoản của bạn đã được xoá vĩnh viễn."})

        # Có đơn cũ: xoá thông tin cá nhân trên tài khoản, khoá vĩnh viễn
        tk.email = f"xoa-{tk.pk}{DUOI_EMAIL_DA_HUY}"
        tk.ho_ten = "Tài khoản đã huỷ"
        tk.so_dien_thoai = tk.dia_chi = tk.ngay_sinh = None
        tk.mat_khau = make_password(None)
        tk.trang_thai = TaiKhoan.TrangThai.BI_KHOA
        tk.save()
        return Response({"detail": "Tài khoản của bạn đã được huỷ. Lịch sử đơn cũ được giữ "
                                   "lại ẩn danh để đối soát."})


class DoiMatKhauView(APIView):
    """POST /api/auth/change-password/  (cần token) -> đổi mật khẩu của chính mình."""

    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap]

    def post(self, request):
        serializer = DoiMatKhauSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        tai_khoan = request.user
        tai_khoan.set_mat_khau(serializer.validated_data["mat_khau_moi"])
        tai_khoan.dung_mk_tam = False
        tai_khoan.save(update_fields=["mat_khau", "dung_mk_tam"])
        # Token cũ gắn "dấu vân tay" của mật khẩu cũ nên hết hiệu lực (các máy khác bị đăng xuất).
        # Trả token mới để chính phiên đang đổi mật khẩu vẫn đăng nhập tiếp được.
        return Response({"detail": "Đổi mật khẩu thành công.", "token": tao_token(tai_khoan)})


# ---------------------------------------------------------------------------
# Quản trị viên quản lý tài khoản


class QuanLyTaiKhoanMixin:
    authentication_classes = [TokenTaiKhoan]
    permission_classes = [DaDangNhap, LaQuanTri]
    serializer_class = QuanLyTaiKhoanSerializer

    def get_queryset(self):
        return TaiKhoan.objects.annotate(so_don=Count("don_dat")).order_by("ma_tk")


class DanhSachTaiKhoanView(QuanLyTaiKhoanMixin, generics.ListAPIView):
    """GET /api/auth/users/?q=..&vai_tro=..&trang_thai=.. (admin)"""

    def get_queryset(self):
        # tài khoản khách đã tự huỷ (ẩn danh hoá) không hiện cho admin nữa
        qs = super().get_queryset().exclude(email__endswith=DUOI_EMAIL_DA_HUY)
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
    """PATCH /api/auth/users/<id>/ (admin)
        {"vai_tro": "QUAN_TRI"}   -> đổi vai trò
        {"trang_thai": "BI_KHOA"} -> khoá: token cũ bị từ chối ngay ở lần gọi API kế tiếp

    Admin chỉ được GIÁM SÁT và KHOÁ / MỞ KHOÁ, KHÔNG được xoá tài khoản
    (giữ nguyên lịch sử giao dịch, doanh thu; tránh thao tác không hoàn tác được).
    Gọi DELETE -> 405 Method Not Allowed.
    """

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

    @transaction.atomic
    def post(self, request, pk):
        tk = generics.get_object_or_404(self.get_queryset(), pk=pk)
        serializer = MatKhauMoiAdminSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        mk = serializer.validated_data.get("mat_khau_moi") or tao_mat_khau_tam()
        tk.set_mat_khau(mk)  # chỉ lưu bản băm vào CSDL
        tk.dung_mk_tam = True
        tk.save(update_fields=["mat_khau", "dung_mk_tam"])
        now = timezone.now()
        tk.yeu_cau_mat_khau.filter(
            trang_thai=YeuCauMatKhau.TrangThai.CHO_XU_LY
        ).update(
            trang_thai=YeuCauMatKhau.TrangThai.DA_XU_LY,
            ngay_xu_ly=now,
            nguoi_xu_ly=request.user,
        )
        return Response({"mat_khau_tam": mk, "detail": f"Đã đặt lại mật khẩu cho {tk.email}."})


class DanhSachYeuCauMatKhauView(QuanLyTaiKhoanMixin, generics.ListAPIView):
    serializer_class = YeuCauMatKhauAdminSerializer

    def get_queryset(self):
        queryset = YeuCauMatKhau.objects.select_related("tai_khoan", "nguoi_xu_ly")
        state = self.request.query_params.get(
            "trang_thai", YeuCauMatKhau.TrangThai.CHO_XU_LY
        )
        return queryset.filter(trang_thai=state)


class TuChoiYeuCauMatKhauView(QuanLyTaiKhoanMixin, APIView):
    def post(self, request, pk):
        row = generics.get_object_or_404(YeuCauMatKhau, pk=pk)
        if row.trang_thai != YeuCauMatKhau.TrangThai.CHO_XU_LY:
            return Response(
                {"detail": "Yêu cầu này đã được xử lý."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = TuChoiYeuCauMatKhauSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row.trang_thai = YeuCauMatKhau.TrangThai.TU_CHOI
        row.ngay_xu_ly = timezone.now()
        row.nguoi_xu_ly = request.user
        row.ghi_chu_admin = serializer.validated_data.get("ghi_chu_admin", "")
        row.save(update_fields=[
            "trang_thai", "ngay_xu_ly", "nguoi_xu_ly", "ghi_chu_admin",
        ])
        return Response(YeuCauMatKhauAdminSerializer(row).data)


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
