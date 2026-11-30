from django.urls import path

from .views import DangKyView, DangNhapView, DoiMatKhauView, ToiView

urlpatterns = [
    path("register/", DangKyView.as_view(), name="dang-ky"),
    path("login/", DangNhapView.as_view(), name="dang-nhap"),
    path("me/", ToiView.as_view(), name="toi"),
    path("change-password/", DoiMatKhauView.as_view(), name="doi-mat-khau"),
]
