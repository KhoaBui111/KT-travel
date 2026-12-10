from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from bookings.views import (
    MaGiamGiaDangCoView,
    MaGiamGiaDetailView,
    MaGiamGiaListCreateView,
    MaGiamGiaOrdersView,
    PhanCongView,
    QuanLyNhanVienView,
)
from tours.views import LuuTruChuyenDiView, TourViewSet

router = DefaultRouter()
router.register(r"tours", TourViewSet, basename="tour")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/bookings/", include("bookings.urls")),
    path("api/coupons/", MaGiamGiaListCreateView.as_view(), name="coupons"),
    path("api/coupons/available/", MaGiamGiaDangCoView.as_view(), name="coupons-available"),
    path(
        "api/coupons/<int:pk>/orders/",
        MaGiamGiaOrdersView.as_view(),
        name="coupon-orders",
    ),
    path(
        "api/coupons/<int:pk>/", MaGiamGiaDetailView.as_view(), name="coupon-detail"
    ),
    path("api/staff/", QuanLyNhanVienView.as_view(), name="staff"),
    path("api/staff/<int:pk>/", QuanLyNhanVienView.as_view(), name="staff-detail"),
    path(
        "api/tours/departures/<int:ma_lkh>/staff/",
        PhanCongView.as_view(),
        name="departure-staff",
    ),
    path(
        "api/tours/departures/<int:ma_lkh>/staff/<int:ma_phan_cong>/",
        PhanCongView.as_view(),
        name="departure-staff-detail",
    ),
    path(
        "api/tours/departures/<int:ma_lkh>/hotels/",
        LuuTruChuyenDiView.as_view(),
        name="departure-hotels",
    ),
    path("api/", include(router.urls)),
]
