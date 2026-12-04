from django.urls import path

from .views import (
    BaoGiaView,
    CancellationPolicyView,
    DanhGiaView,
    DonDatTourDetailView,
    DonDatTourListCreateView,
    HoanThanhDonView,
    HuyDonView,
    MaGiamGiaDetailView,
    MaGiamGiaListCreateView,
    NhomTuoiView,
    ThanhToanVNPayView,
    ThongKeView,
    TraCuuDonView,
    VNPayIPNView,
    VNPayReturnView,
    XacNhanHoanTienView,
    XacNhanThanhToanView,
)

urlpatterns = [
    path("cancellation-policy/", CancellationPolicyView.as_view(), name="cancellation-policy"),
    path("", DonDatTourListCreateView.as_view(), name="don-dat-tour"),
    path("quote/", BaoGiaView.as_view(), name="bao-gia"),
    path("age-groups/", NhomTuoiView.as_view(), name="nhom-tuoi"),
    path("lookup/", TraCuuDonView.as_view(), name="tra-cuu-don"),
    path("stats/", ThongKeView.as_view(), name="thong-ke"),
    path("<int:pk>/", DonDatTourDetailView.as_view(), name="chi-tiet-don"),
    path("<int:pk>/cancel/", HuyDonView.as_view(), name="huy-don"),
    path("<int:pk>/vnpay/", ThanhToanVNPayView.as_view(), name="thanh-toan-vnpay"),
    path("<int:pk>/confirm-payment/", XacNhanThanhToanView.as_view(), name="xac-nhan-tt"),
    path("<int:pk>/refund/", XacNhanHoanTienView.as_view(), name="xac-nhan-hoan-tien"),
    path("<int:pk>/review/", DanhGiaView.as_view(), name="danh-gia"),
    path("<int:pk>/complete/", HoanThanhDonView.as_view(), name="hoan-thanh"),
    path("vnpay/return/", VNPayReturnView.as_view(), name="vnpay-return"),
    path("vnpay/ipn/", VNPayIPNView.as_view(), name="vnpay-ipn"),
]
