from django.urls import path

from .views import (
    DangKyView,
    DangNhapGoogleView,
    DangNhapView,
    DanhSachTaiKhoanView,
    DanhSachYeuCauMatKhauView,
    DatLaiMatKhauView,
    DoiMatKhauView,
    PasswordResetConfirmView,
    PasswordResetView,
    SuaTaiKhoanView,
    ToiView,
    TuChoiYeuCauMatKhauView,
)

urlpatterns = [
    path("register/", DangKyView.as_view(), name="dang-ky"),
    path("login/", DangNhapView.as_view(), name="dang-nhap"),
    path("password-reset/", PasswordResetView.as_view(), name="password-reset"),
    path(
        "password-reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="password-reset-confirm",
    ),
    path(
        "password-requests/",
        DanhSachYeuCauMatKhauView.as_view(),
        name="password-requests",
    ),
    path(
        "password-requests/<int:pk>/reject/",
        TuChoiYeuCauMatKhauView.as_view(),
        name="password-request-reject",
    ),
    path("google/", DangNhapGoogleView.as_view(), name="dang-nhap-google"),
    path("me/", ToiView.as_view(), name="toi"),
    path("change-password/", DoiMatKhauView.as_view(), name="doi-mat-khau"),
    path("users/", DanhSachTaiKhoanView.as_view(), name="ds-tai-khoan"),
    path("users/<int:pk>/", SuaTaiKhoanView.as_view(), name="sua-tai-khoan"),
    path("users/<int:pk>/reset-password/", DatLaiMatKhauView.as_view(), name="dat-lai-mk"),
]
