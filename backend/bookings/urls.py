from django.urls import path

from .views import BaoGiaView, DonDatTourDetailView, DonDatTourListCreateView, HuyDonView

urlpatterns = [
    path("", DonDatTourListCreateView.as_view(), name="don-dat-tour"),
    path("quote/", BaoGiaView.as_view(), name="bao-gia"),
    path("<int:pk>/", DonDatTourDetailView.as_view(), name="chi-tiet-don"),
    path("<int:pk>/cancel/", HuyDonView.as_view(), name="huy-don"),
]
