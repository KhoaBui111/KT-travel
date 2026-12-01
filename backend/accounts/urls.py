from django.urls import path

from .views import (
    DangKyView,
    DangNhapView,
    DanhSachTaiKhoanView,
    DatLaiMatKhauView,
    DoiMatKhauView,
    SuaTaiKhoanView,
    ToiView,
)

urlpatterns = [
    path("register/", DangKyView.as_view(), name="dang-ky"),
    path("login/", DangNhapView.as_view(), name="dang-nhap"),
    path("me/", ToiView.as_view(), name="toi"),
    path("change-password/", DoiMatKhauView.as_view(), name="doi-mat-khau"),
    path("users/", DanhSachTaiKhoanView.as_view(), name="ds-tai-khoan"),
    path("users/<int:pk>/", SuaTaiKhoanView.as_view(), name="sua-tai-khoan"),
    path("users/<int:pk>/reset-password/", DatLaiMatKhauView.as_view(), name="dat-lai-mk"),
]
