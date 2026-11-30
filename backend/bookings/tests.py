from datetime import date, timedelta

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import TaiKhoan
from accounts.token import tao_token
from tours.models import LichKhoiHanh, Tour

from .models import DonDatTour, NhomTuoi


def dang_nhap(email, vai_tro="KHACH_HANG"):
    tk = TaiKhoan(email=email, ho_ten="Test", vai_tro=vai_tro)
    tk.set_mat_khau("DuLich@2026")
    tk.save()
    return tk, {"HTTP_AUTHORIZATION": f"Bearer {tao_token(tk)}"}


def sinh_nam_truoc(so_tuoi, moc):
    """Ngày sinh để tới ngày `moc` người đó vừa tròn `so_tuoi` tuổi + 10 ngày."""
    return date(moc.year - so_tuoi, moc.month, 1) - timedelta(days=10)


class DatTourBase(APITestCase):
    """Dữ liệu dùng chung: 1 tour, 1 lịch khởi hành 5 chỗ sau 40 ngày, 1 khách đã đăng nhập."""

    url = "/api/bookings/"

    def setUp(self):
        self.khach, self.auth = dang_nhap("khach@kt.vn")
        tour = Tour.objects.create(
            ten_tour="Đà Lạt 3N2Đ", gia_co_ban=2_000_000, so_ngay=3, so_dem=2,
            diem_khoi_hanh="TP.HCM", diem_den="Đà Lạt",
        )
        self.ngay_di = date.today() + timedelta(days=40)
        self.lkh = LichKhoiHanh.objects.create(
            tour=tour, ngay_khoi_hanh=self.ngay_di,
            ngay_ket_thuc=self.ngay_di + timedelta(days=2),
            gia_nguoi_lon=2_000_000, tong_so_cho=5,
        )

    def hanh_khach(self, *tuoi):
        return [
            {"ho_ten": f"Khách {i}", "ngay_sinh": sinh_nam_truoc(t, self.ngay_di).isoformat()}
            for i, t in enumerate(tuoi, start=1)
        ]

    def du_lieu(self, *tuoi, **them):
        return {
            "lich_khoi_hanh": self.lkh.ma_lkh,
            "hanh_khach": self.hanh_khach(*tuoi),
            "ho_ten_lien_he": "Nguyễn Văn A",
            "sdt_lien_he": "0909 123 456",
            "email_lien_he": "a@gmail.com",
            "phuong_thuc_tt": "VNPAY",
            **them,
        }


class DatTourAPITest(DatTourBase):

    # ---------- dữ liệu cấu hình ----------
    def test_migration_tao_san_3_nhom_tuoi(self):
        self.assertEqual(NhomTuoi.objects.count(), 3)

    # ---------- báo giá ----------
    def test_bao_gia_theo_nhom_tuoi(self):
        # 2 người lớn (30, 12 tuổi) + 1 trẻ em (8 tuổi) + 1 em bé (1 tuổi)
        res = self.client.post(f"{self.url}quote/", self.du_lieu(30, 12, 8, 1), format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertEqual((res.data["so_nguoi_lon"], res.data["so_tre_em"], res.data["so_em_be"]),
                         (2, 1, 1))
        self.assertEqual(res.data["so_cho_can"], 3)  # em bé không chiếm chỗ
        self.assertEqual(res.data["tong_tien"], 2_000_000 * 2 + 1_500_000)
        self.assertTrue(res.data["du_cho"])

    def test_bao_gia_khong_can_dang_nhap(self):
        res = self.client.post(f"{self.url}quote/", self.du_lieu(30), format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    # ---------- đặt tour ----------
    def test_dat_tour_thanh_cong_tru_cho(self):
        res = self.client.post(self.url, self.du_lieu(30, 8, 1), format="json", **self.auth)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertEqual(res.data["trang_thai"], "CHO_THANH_TOAN")
        self.assertEqual(res.data["tong_tien"], 3_500_000)
        self.assertEqual(res.data["sdt_lien_he"], "0909123456")
        self.assertEqual(len(res.data["hanh_khach"]), 3)
        self.lkh.refresh_from_db()
        self.assertEqual(self.lkh.so_cho_da_dat, 2)
        don = DonDatTour.objects.get()
        self.assertEqual(don.tai_khoan, self.khach)
        # VNPay giữ chỗ 30 phút
        self.assertEqual(round((don.han_giu_cho - don.ngay_dat).total_seconds() / 60), 30)

    def test_phai_dang_nhap_moi_dat_duoc(self):
        res = self.client.post(self.url, self.du_lieu(30), format="json")
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_khong_ban_qua_so_cho(self):
        self.lkh.so_cho_da_dat = 4
        self.lkh.save()
        res = self.client.post(self.url, self.du_lieu(30, 25), format="json", **self.auth)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Chỉ còn 1 chỗ", str(res.data))
        self.assertFalse(DonDatTour.objects.exists())

    def test_phai_co_nguoi_lon_va_em_be_di_kem(self):
        res = self.client.post(self.url, self.du_lieu(8), format="json", **self.auth)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        res = self.client.post(self.url, self.du_lieu(30, 1, 1), format="json", **self.auth)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_khong_dat_ngay_da_qua_hoac_dong(self):
        self.lkh.trang_thai = "DA_DONG"
        self.lkh.save()
        res = self.client.post(self.url, self.du_lieu(30), format="json", **self.auth)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_sdt_va_ngay_sinh_sai(self):
        res = self.client.post(
            self.url, self.du_lieu(30, sdt_lien_he="12345"), format="json", **self.auth
        )
        self.assertIn("sdt_lien_he", res.data)
        data = self.du_lieu(30)
        data["hanh_khach"][0]["ngay_sinh"] = (date.today() + timedelta(days=1)).isoformat()
        res = self.client.post(self.url, data, format="json", **self.auth)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    # ---------- xem đơn ----------
    def test_chi_xem_duoc_don_cua_minh(self):
        don = self.client.post(self.url, self.du_lieu(30), format="json", **self.auth).data
        _, auth_khac = dang_nhap("khac@kt.vn")
        self.assertEqual(len(self.client.get(self.url, **self.auth).data), 1)
        self.assertEqual(len(self.client.get(self.url, **auth_khac).data), 0)
        res = self.client.get(f"{self.url}{don['id']}/", **auth_khac)
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)
        _, auth_admin = dang_nhap("admin@kt.vn", "QUAN_TRI")
        res = self.client.get(f"{self.url}{don['id']}/", **auth_admin)
        self.assertEqual(res.status_code, status.HTTP_200_OK)


class HuyDonAPITest(DatTourBase):

    def dat(self, *tuoi):
        res = self.client.post(self.url, self.du_lieu(*tuoi), format="json", **self.auth)
        self.assertEqual(res.status_code, 201, res.data)
        return res.data["id"]

    def huy_url(self, ma_don):
        return f"{self.url}{ma_don}/cancel/"

    def test_huy_don_chua_thanh_toan_mien_phi_va_tra_cho(self):
        ma_don = self.dat(30, 8, 1)  # 2 chỗ (em bé không chiếm chỗ)
        xem = self.client.get(self.huy_url(ma_don), **self.auth).data
        self.assertEqual((xem["da_thanh_toan"], xem["phi_huy"]), (False, 0))
        res = self.client.post(self.huy_url(ma_don), {"ly_do": "Đổi kế hoạch"}, format="json",
                               **self.auth)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["trang_thai"], "DA_HUY")
        self.assertEqual(res.data["ly_do_huy"], "Đổi kế hoạch")
        self.lkh.refresh_from_db()
        self.assertEqual(self.lkh.so_cho_da_dat, 0)

    def test_huy_don_da_thanh_toan_tinh_phi_theo_so_ngay(self):
        ma_don = self.dat(30)  # 2.000.000
        DonDatTour.objects.filter(pk=ma_don).update(trang_thai="DA_XAC_NHAN")
        # còn 40 ngày (>= 15 ngày) -> phí 0%
        self.assertEqual(self.client.get(self.huy_url(ma_don), **self.auth).data["phi_huy"], 0)
        # dời ngày khởi hành còn 5 ngày -> phí 50%
        LichKhoiHanh.objects.filter(pk=self.lkh.pk).update(
            ngay_khoi_hanh=date.today() + timedelta(days=5),
            ngay_ket_thuc=date.today() + timedelta(days=7),
        )
        res = self.client.post(self.huy_url(ma_don), {}, format="json", **self.auth)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data["phi_huy"], res.data["so_tien_hoan"]), (1_000_000, 1_000_000))

    def test_khong_huy_2_lan_va_khong_huy_don_nguoi_khac(self):
        ma_don = self.dat(30)
        _, auth_khac = dang_nhap("khac@kt.vn")
        res = self.client.post(self.huy_url(ma_don), {}, format="json", **auth_khac)
        self.assertEqual(res.status_code, 404)
        self.client.post(self.huy_url(ma_don), {}, format="json", **self.auth)
        res = self.client.post(self.huy_url(ma_don), {}, format="json", **self.auth)
        self.assertEqual(res.status_code, 400)
        self.lkh.refresh_from_db()
        self.assertEqual(self.lkh.so_cho_da_dat, 0)  # không bị trả chỗ 2 lần

    def test_tu_huy_don_qua_han_giu_cho(self):
        ma_don = self.dat(30, 25)
        luc_nay = timezone.now()  # giả lập: đặt 2 giờ trước, hạn giữ chỗ đã hết 1 giờ trước
        DonDatTour.objects.filter(pk=ma_don).update(
            ngay_dat=luc_nay - timedelta(hours=2), han_giu_cho=luc_nay - timedelta(hours=1)
        )
        # Xem danh sách tour -> hệ thống tự huỷ đơn quá hạn và nhả chỗ
        tours = self.client.get("/api/tours/").data
        self.assertEqual(tours[0]["departures"][0]["seats_left"], 5)
        don = DonDatTour.objects.get(pk=ma_don)
        self.assertEqual(don.trang_thai, "DA_HUY")
        self.assertIn("Quá hạn", don.ly_do_huy)
