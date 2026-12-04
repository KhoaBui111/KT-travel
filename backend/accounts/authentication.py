"""Đọc header "Authorization: Bearer <token>" để biết ai đang gọi API."""

from rest_framework import authentication, exceptions, permissions

from .models import TaiKhoan
from .token import dau_van_tay_mat_khau, doc_token


class TokenTaiKhoan(authentication.BaseAuthentication):
    keyword = "Bearer"

    def authenticate(self, request):
        header = authentication.get_authorization_header(request).decode()
        if not header.startswith(self.keyword + " "):
            return None  # không gửi token -> coi như khách vãng lai

        du_lieu = doc_token(header[len(self.keyword) + 1 :].strip())
        if not isinstance(du_lieu, dict) or du_lieu.get("ma_tk") is None:
            raise exceptions.AuthenticationFailed("Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")

        tai_khoan = TaiKhoan.objects.filter(ma_tk=du_lieu["ma_tk"]).first()
        if tai_khoan is None or tai_khoan.trang_thai != TaiKhoan.TrangThai.HOAT_DONG:
            raise exceptions.AuthenticationFailed("Tài khoản không tồn tại hoặc đã bị khóa.")
        if du_lieu.get("mat_khau_dau_van_tay") != dau_van_tay_mat_khau(tai_khoan.mat_khau):
            raise exceptions.AuthenticationFailed("Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
        return (tai_khoan, None)

    def authenticate_header(self, request):
        return self.keyword  # để DRF trả 401 thay vì 403 khi thiếu token


class DaDangNhap(permissions.IsAuthenticated):
    """Giống IsAuthenticated nhưng báo lỗi bằng tiếng Việt."""

    message = "Bạn cần đăng nhập để thực hiện thao tác này."

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            raise exceptions.NotAuthenticated(self.message)
        return True


class LaQuanTriHoacChiDoc(permissions.BasePermission):
    """GET/HEAD/OPTIONS: ai cũng được. Thêm/sửa/xoá: phải đăng nhập bằng tài khoản QUAN_TRI."""

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        if not getattr(request.user, "is_authenticated", False):
            raise exceptions.NotAuthenticated("Bạn cần đăng nhập bằng tài khoản quản trị.")
        if getattr(request.user, "vai_tro", None) != "QUAN_TRI":
            raise exceptions.PermissionDenied("Chỉ quản trị viên mới được thực hiện thao tác này.")
        return True


class LaQuanTri(permissions.BasePermission):
    """Chỉ tài khoản QUAN_TRI (dùng sau DaDangNhap)."""

    def has_permission(self, request, view):
        if getattr(request.user, "vai_tro", None) != TaiKhoan.VaiTro.QUAN_TRI:
            raise exceptions.PermissionDenied("Chỉ quản trị viên được thực hiện thao tác này.")
        return True
