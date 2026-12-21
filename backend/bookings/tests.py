from datetime import date, datetime, time, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.parse import parse_qsl, urlparse
from zoneinfo import ZoneInfo

from anymail.exceptions import AnymailError
from django.core import mail
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from accounts.models import TaiKhoan
from accounts.token import tao_token
from tours.models import LichKhoiHanh, LuuTru, NhanVien, PhanCong, Tour

from . import emails, services, vnpay
from .models import (
    DonDatTour,
    HoanTien,
    MaGiamGia,
    NhomTuoi,
    ThamSo,
    ThanhToan,
)


def dang_nhap(email, vai_tro="KHACH_HANG"):
    tk = TaiKhoan(email=email, ho_ten="Test", vai_tro=vai_tro)
    tk.set_mat_khau("DuLich@2026")
    tk.save()
    return tk, {"HTTP_AUTHORIZATION": f"Bearer {tao_token(tk)}"}


def sinh_nam_truoc(so_tuoi, moc):
    """Ngày sinh để tới ngày `moc` người đó vừa tròn `so_tuoi` tuổi + 10 ngày."""
    return date(moc.year - so_tuoi, moc.month, 1) - timedelta(days=10)


class TestAnymailError(AnymailError):
    def __init__(self, status_code, response):
        super().__init__("provider rejected email")
        self.status_code = status_code
        self.response = response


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

    # ---------- họ tên tối thiểu 2 ký tự ----------
    def test_ho_ten_hanh_khach_duoi_2_ky_tu_bi_tu_choi(self):
        data = self.du_lieu(30)
        data["hanh_khach"][0]["ho_ten"] = " A "
        res = self.client.post(self.url, data, format="json", **self.auth)
        self.assertEqual(res.status_code, 400)
        self.assertIn("ít nhất 2 ký tự", str(res.data))
        self.assertFalse(DonDatTour.objects.exists())

    def test_ho_ten_lien_he_duoi_2_ky_tu_bi_tu_choi(self):
        res = self.client.post(
            self.url, self.du_lieu(30, ho_ten_lien_he="B"), format="json", **self.auth
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("ho_ten_lien_he", res.data)

    def test_ho_ten_2_ky_tu_hop_le(self):
        data = self.du_lieu(30, ho_ten_lien_he="An")
        data["hanh_khach"][0]["ho_ten"] = "An"
        res = self.client.post(self.url, data, format="json", **self.auth)
        self.assertEqual(res.status_code, 201, res.data)

    # ---------- dữ liệu cấu hình ----------
    def test_migration_tao_san_3_nhom_tuoi(self):
        self.assertEqual(NhomTuoi.objects.count(), 3)

    def tao_ma(self, **overrides):
        data = {
            "ma": "SAVE10", "loai": MaGiamGia.Loai.PHAN_TRAM, "gia_tri": 10,
            "ngay_bat_dau": date.today() - timedelta(days=1),
            "ngay_ket_thuc": date.today() + timedelta(days=1),
        }
        data.update(overrides)
        return MaGiamGia.objects.create(**data)

    def test_khach_xem_danh_sach_ma_dang_dung_duoc(self):
        hom_nay = services.ngay_hom_nay_viet_nam()
        self.tao_ma(ma="DUNGDUOC")
        self.tao_ma(ma="TAMDUNG", trang_thai=MaGiamGia.TrangThai.TAM_DUNG)
        self.tao_ma(ma="HETHAN", ngay_bat_dau=hom_nay - timedelta(days=9),
                    ngay_ket_thuc=hom_nay - timedelta(days=1))
        self.tao_ma(ma="HETLUOT", so_luot_toi_da=1, so_luot_da_dung=1)
        da_dung = self.tao_ma(ma="DADUNG")
        res = self.client.post(self.url, self.du_lieu(30, ma_giam_gia="DADUNG"),
                               format="json", **self.auth)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)

        ds = self.client.get("/api/coupons/available/", **self.auth)
        self.assertEqual(ds.status_code, status.HTTP_200_OK)
        self.assertEqual([m["ma"] for m in ds.data], ["DUNGDUOC"])
        self.assertNotIn("so_luot_da_dung", ds.data[0])
        self.assertEqual(self.client.get("/api/coupons/available/").status_code, 401)
        self.assertTrue(MaGiamGia.objects.filter(pk=da_dung.pk).exists())

    def test_coupon_discount_quote_and_booking_count(self):
        self.tao_ma(giam_toi_da=100_000)
        body = self.du_lieu(30, ma_giam_gia="save10")
        quote = self.client.post(f"{self.url}quote/", body, format="json", **self.auth)
        self.assertEqual(quote.status_code, 200, quote.data)
        self.assertEqual(quote.data["so_tien_giam"], 100_000)
        booked = self.client.post(self.url, body, format="json", **self.auth)
        self.assertEqual(booked.status_code, 201, booked.data)
        self.assertEqual(booked.data["tong_tien"], 1_900_000)
        self.assertEqual(MaGiamGia.objects.get().so_luot_da_dung, 1)

    def test_fixed_coupon_is_capped_at_order_floor(self):
        self.tao_ma(loai=MaGiamGia.Loai.SO_TIEN, gia_tri=9_000_000)
        quote = self.client.post(
            f"{self.url}quote/", self.du_lieu(30, ma_giam_gia="SAVE10"), format="json"
        )
        self.assertEqual(quote.data["so_tien_giam"], 1_990_000)

    def test_coupon_keeps_order_at_least_ten_thousand(self):
        self.tao_ma(loai=MaGiamGia.Loai.SO_TIEN, gia_tri=2_000_000)
        discount = services.tinh_tien_giam("SAVE10", Decimal("50000"), self.khach)
        self.assertEqual(discount, Decimal("40000"))
        self.assertEqual(Decimal("50000") - discount, Decimal("10000"))

    def test_coupon_rejects_expired_paused_and_minimum(self):
        for data in (
            {"ngay_ket_thuc": date.today() - timedelta(days=1)},
            {"trang_thai": MaGiamGia.TrangThai.TAM_DUNG},
            {"don_toi_thieu": 9_000_000},
        ):
            MaGiamGia.objects.all().delete()
            self.tao_ma(**data)
            response = self.client.post(
                f"{self.url}quote/", self.du_lieu(30, ma_giam_gia="SAVE10"), format="json"
            )
            self.assertEqual(response.status_code, 400)

    def test_coupon_single_use_and_unpaid_cancel_releases_use(self):
        self.tao_ma(so_luot_toi_da=1)
        first = self.client.post(
            self.url, self.du_lieu(30, ma_giam_gia="SAVE10"), format="json", **self.auth
        )
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(self.client.post(
            self.url, self.du_lieu(30, ma_giam_gia="SAVE10"), format="json", **self.auth
        ).status_code, 400)
        cancelled = self.client.post(f"{self.url}{first.data['id']}/cancel/", {}, format="json",
                                     **self.auth)
        self.assertEqual(cancelled.status_code, 200, cancelled.data)
        self.assertEqual(MaGiamGia.objects.get().so_luot_da_dung, 0)

    def test_account_cannot_reuse_coupon_and_paid_cancel_keeps_use(self):
        self.tao_ma()
        payload = self.du_lieu(30, ma_giam_gia="SAVE10")
        first = self.client.post(self.url, payload, format="json", **self.auth)
        self.assertEqual(first.status_code, 201, first.data)
        second = self.client.post(self.url, payload, format="json", **self.auth)
        self.assertEqual(second.status_code, 400)
        DonDatTour.objects.filter(pk=first.data["id"]).update(trang_thai="DA_XAC_NHAN")
        don = DonDatTour.objects.get(pk=first.data["id"])
        ThanhToan.objects.create(
            don=don,
            so_tien=don.tong_tien,
            phuong_thuc=don.phuong_thuc_tt,
            trang_thai=ThanhToan.TrangThai.THANH_CONG,
        )
        self.client.post(f"{self.url}{first.data['id']}/cancel/", {}, format="json", **self.auth)
        self.assertEqual(MaGiamGia.objects.get().so_luot_da_dung, 1)

    def test_hold_deadline_is_capped_and_expired_window_rejected(self):
        today = services.ngay_hom_nay_viet_nam()
        now = datetime.combine(today, time(12), ZoneInfo("Asia/Ho_Chi_Minh"))
        departure = today + timedelta(days=1)
        deadline = services.han_giu_cho("CHUYEN_KHOAN", now, departure)
        self.assertEqual(deadline, datetime.combine(today, time.max, now.tzinfo))
        past_deadline = deadline + timedelta(microseconds=1)
        self.assertLess(
            services.han_giu_cho("CHUYEN_KHOAN", past_deadline, departure), past_deadline
        )

        self.lkh.ngay_khoi_hanh = departure
        self.lkh.save(update_fields=["ngay_khoi_hanh"])
        with patch("bookings.services.lay_lich_mo_ban", return_value=self.lkh):
            with patch("bookings.services.timezone.now", return_value=past_deadline):
                response = self.client.post(
                    self.url, self.du_lieu(30), format="json", **self.auth
                )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Đã quá hạn đặt", str(response.data))

    def test_coupon_admin_api_denies_customer_and_has_no_delete(self):
        response = self.client.get("/api/coupons/", **self.auth)
        self.assertEqual(response.status_code, 403)
        _, admin = dang_nhap("admin-coupon@kt.vn", "QUAN_TRI")
        coupon = self.tao_ma()
        response = self.client.delete(f"/api/coupons/{coupon.pk}/", **admin)
        self.assertEqual(response.status_code, 405)

    def test_coupon_api_rejects_lowercase_duplicate_with_normalized_message(self):
        self.tao_ma(ma="QA10")
        _, admin = dang_nhap("coupon-create-admin@kt.vn", "QUAN_TRI")
        payload = {
            "ma": "qa10",
            "loai": MaGiamGia.Loai.PHAN_TRAM,
            "gia_tri": 10,
            "ngay_bat_dau": date.today().isoformat(),
            "ngay_ket_thuc": (date.today() + timedelta(days=1)).isoformat(),
        }

        response = self.client.post("/api/coupons/", payload, format="json", **admin)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data, {"ma": ["Mã giảm giá này đã tồn tại."]})

    def test_coupon_api_rejects_patch_to_an_existing_code(self):
        self.tao_ma(ma="QA10")
        other = self.tao_ma(ma="WELCOME")
        _, admin = dang_nhap("coupon-update-admin@kt.vn", "QUAN_TRI")

        response = self.client.patch(
            f"/api/coupons/{other.pk}/", {"ma": " qa10 "}, format="json", **admin
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data, {"ma": ["Mã giảm giá này đã tồn tại."]})

    def test_coupon_validation_covers_amount_dates_and_limits(self):
        _, admin = dang_nhap("coupon-validation-admin@kt.vn", "QUAN_TRI")
        today = date.today()
        invalid_payloads = [
            (
                {
                    "ma": "PCT150", "loai": "PHAN_TRAM", "gia_tri": 150,
                    "ngay_bat_dau": today.isoformat(),
                    "ngay_ket_thuc": (today + timedelta(days=1)).isoformat(),
                },
                "gia_tri",
                "Giảm theo phần trăm chỉ từ 1 đến 100%.",
            ),
            (
                {
                    "ma": "PCT000", "loai": "PHAN_TRAM", "gia_tri": 0,
                    "ngay_bat_dau": today.isoformat(),
                    "ngay_ket_thuc": (today + timedelta(days=1)).isoformat(),
                },
                "gia_tri",
                "Giảm theo phần trăm chỉ từ 1 đến 100%.",
            ),
            (
                {
                    "ma": "FIX999", "loai": "SO_TIEN", "gia_tri": 999,
                    "ngay_bat_dau": today.isoformat(),
                    "ngay_ket_thuc": (today + timedelta(days=1)).isoformat(),
                },
                "gia_tri",
                "Mức giảm tiền phải từ 1.000đ.",
            ),
            (
                {
                    "ma": "BADDATE", "loai": "PHAN_TRAM", "gia_tri": 10,
                    "ngay_bat_dau": today.isoformat(),
                    "ngay_ket_thuc": (today - timedelta(days=1)).isoformat(),
                },
                "ngay_ket_thuc",
                "Ngày kết thúc phải sau hoặc bằng ngày bắt đầu.",
            ),
            (
                {
                    "ma": "BADMIN", "loai": "PHAN_TRAM", "gia_tri": 10,
                    "don_toi_thieu": -1,
                    "ngay_bat_dau": today.isoformat(),
                    "ngay_ket_thuc": (today + timedelta(days=1)).isoformat(),
                },
                "don_toi_thieu",
                "Đơn tối thiểu không được âm.",
            ),
            (
                {
                    "ma": "BADMAX", "loai": "PHAN_TRAM", "gia_tri": 10,
                    "so_luot_toi_da": 0,
                    "ngay_bat_dau": today.isoformat(),
                    "ngay_ket_thuc": (today + timedelta(days=1)).isoformat(),
                },
                "so_luot_toi_da",
                "Lượt tối đa phải từ 1 trở lên hoặc để trống.",
            ),
        ]

        for payload, field, message in invalid_payloads:
            with self.subTest(code=payload["ma"]):
                response = self.client.post(
                    "/api/coupons/", payload, format="json", **admin
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertEqual(response.data[field], [message])

        fixed_payload = {
            "ma": "FIXED1000", "loai": "SO_TIEN", "gia_tri": 1000,
            "giam_toi_da": 500,
            "ngay_bat_dau": today.isoformat(),
            "ngay_ket_thuc": (today + timedelta(days=1)).isoformat(),
        }
        fixed = self.client.post(
            "/api/coupons/", fixed_payload, format="json", **admin
        )
        self.assertEqual(fixed.status_code, status.HTTP_201_CREATED, fixed.data)
        self.assertIsNone(MaGiamGia.objects.get(ma="FIXED1000").giam_toi_da)

        capped_coupon = self.tao_ma(ma="SWITCHED", giam_toi_da=500_000)
        switched = self.client.patch(
            f"/api/coupons/{capped_coupon.pk}/",
            {"loai": "SO_TIEN", "gia_tri": 1000},
            format="json",
            **admin,
        )
        self.assertEqual(switched.status_code, status.HTTP_200_OK, switched.data)
        self.assertIsNone(MaGiamGia.objects.get(pk=capped_coupon.pk).giam_toi_da)

        coupon = self.tao_ma(so_luot_toi_da=2)
        MaGiamGia.objects.filter(pk=coupon.pk).update(so_luot_da_dung=2)
        patch_response = self.client.patch(
            f"/api/coupons/{coupon.pk}/", {"so_luot_toi_da": 1},
            format="json", **admin,
        )
        self.assertEqual(patch_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("so_luot_toi_da", patch_response.data)

        dated_coupon = self.tao_ma(ma="PATCHDATE")
        bad_date = self.client.patch(
            f"/api/coupons/{dated_coupon.pk}/",
            {"ngay_ket_thuc": (today - timedelta(days=2)).isoformat()},
            format="json",
            **admin,
        )
        self.assertEqual(bad_date.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            bad_date.data["ngay_ket_thuc"],
            ["Ngày kết thúc phải sau hoặc bằng ngày bắt đầu."],
        )

    def test_coupon_integrity_errors_are_mapped_by_constraint_type(self):
        _, admin = dang_nhap("coupon-integrity-admin@kt.vn", "QUAN_TRI")
        payload = {
            "ma": "RACE10", "loai": "PHAN_TRAM", "gia_tri": 10,
            "ngay_bat_dau": date.today().isoformat(),
            "ngay_ket_thuc": (date.today() + timedelta(days=1)).isoformat(),
        }
        with patch(
            "bookings.serializers.MaGiamGiaSerializer.create",
            side_effect=IntegrityError("CHECK constraint failed: mgg_loai_hop_le"),
        ):
            generic = self.client.post("/api/coupons/", payload, format="json", **admin)
        self.assertEqual(generic.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            generic.data, {"detail": ["Dữ liệu mã giảm giá không hợp lệ."]}
        )

        with patch(
            "bookings.serializers.MaGiamGiaSerializer.create",
            side_effect=IntegrityError("UNIQUE constraint failed: ma_giam_gia.ma"),
        ):
            duplicate = self.client.post("/api/coupons/", payload, format="json", **admin)
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(duplicate.data, {"ma": ["Mã giảm giá này đã tồn tại."]})

        coupon = self.tao_ma(ma="UPDATE-RACE")
        with patch(
            "bookings.serializers.MaGiamGiaSerializer.update",
            side_effect=IntegrityError(
                'duplicate key violates unique constraint "ma_giam_gia_ma_key"'
            ),
        ):
            update = self.client.patch(
                f"/api/coupons/{coupon.pk}/", {"ma": "UPDATE-RACE"},
                format="json", **admin,
            )
        self.assertEqual(update.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(update.data, {"ma": ["Mã giảm giá này đã tồn tại."]})

    def test_coupon_orders_endpoint_lists_usage_for_admin_only(self):
        today = services.ngay_hom_nay_viet_nam()
        coupon = self.tao_ma(
            ngay_bat_dau=today - timedelta(days=1),
            ngay_ket_thuc=today + timedelta(days=1),
        )
        booked = self.client.post(
            self.url,
            self.du_lieu(30, ma_giam_gia=coupon.ma),
            format="json",
            **self.auth,
        )
        _, admin = dang_nhap("coupon-orders-admin@kt.vn", "QUAN_TRI")
        url = f"/api/coupons/{coupon.pk}/orders/"

        denied = self.client.get(url, **self.auth)
        response = self.client.get(url, **admin)

        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data[0]["ma_don"], booked.data["id"])
        self.assertEqual(response.data[0]["email_khach"], self.khach.email)
        self.assertIn("ngay_dat", response.data[0])
        self.assertIn("so_tien_giam", response.data[0])

    def test_staff_list_includes_current_assignments_and_all_can_include_past(self):
        _, admin = dang_nhap("staff-assignments-admin@kt.vn", "QUAN_TRI")
        staff = NhanVien.objects.create(
            ten_nv="Assigned staff", so_dien_thoai="0901234567"
        )
        today = services.ngay_hom_nay_viet_nam()
        past_start = today - timedelta(days=10)
        past_lkh = LichKhoiHanh.objects.create(
            tour=self.lkh.tour,
            ngay_khoi_hanh=past_start,
            ngay_ket_thuc=past_start + timedelta(days=2),
            gia_nguoi_lon=2_000_000,
            tong_so_cho=5,
        )
        PhanCong.objects.create(
            nhan_vien=staff,
            lich_khoi_hanh=past_lkh,
            vai_tro=PhanCong.VaiTro.GIAM_SAT,
        )
        PhanCong.objects.create(
            nhan_vien=staff,
            lich_khoi_hanh=self.lkh,
            vai_tro=PhanCong.VaiTro.HUONG_DAN_VIEN,
        )
        later_start = self.ngay_di + timedelta(days=10)
        later_lkh = LichKhoiHanh.objects.create(
            tour=self.lkh.tour,
            ngay_khoi_hanh=later_start,
            ngay_ket_thuc=later_start + timedelta(days=2),
            gia_nguoi_lon=2_000_000,
            tong_so_cho=5,
        )
        PhanCong.objects.create(
            nhan_vien=staff,
            lich_khoi_hanh=later_lkh,
            vai_tro=PhanCong.VaiTro.DIEU_HANH,
        )
        empty_staff = NhanVien.objects.create(
            ten_nv="No trips", so_dien_thoai="0901234568"
        )

        current = self.client.get("/api/staff/", **admin)
        all_trips = self.client.get("/api/staff/?all=1", **admin)
        current_by_id = {row["ma_nv"]: row for row in current.data}
        all_by_id = {row["ma_nv"]: row for row in all_trips.data}

        self.assertEqual(current_by_id[staff.pk]["so_chuyen_sap_toi"], 2)
        self.assertEqual(len(current_by_id[staff.pk]["phan_cong"]), 2)
        self.assertEqual(
            [row["ma_lkh"] for row in current_by_id[staff.pk]["phan_cong"]],
            [self.lkh.pk, later_lkh.pk],
        )
        self.assertEqual(
            current_by_id[staff.pk]["phan_cong"][0]["vai_tro_hien_thi"],
            "Hướng dẫn viên",
        )
        self.assertEqual(
            set(current_by_id[staff.pk]["phan_cong"][0]),
            {
                "ma_phan_cong", "ma_lkh", "ma_tour", "ten_tour", "ngay_khoi_hanh",
                "ngay_ket_thuc", "vai_tro", "vai_tro_hien_thi",
            },
        )
        self.assertEqual(len(all_by_id[staff.pk]["phan_cong"]), 3)
        self.assertEqual(all_by_id[staff.pk]["so_chuyen_sap_toi"], 2)
        self.assertEqual(current_by_id[empty_staff.pk]["so_chuyen_sap_toi"], 0)

    def test_public_policy_and_quote_fee_share_cancel_rule(self):
        policy = self.client.get(f"{self.url}cancellation-policy/")
        self.assertEqual(policy.status_code, 200)
        self.assertEqual(policy.data["THUONG"][0]["tu_ngay"], 15)
        quote = self.client.post(f"{self.url}quote/", self.du_lieu(30), format="json")
        booked = self.client.post(self.url, self.du_lieu(30), format="json", **self.auth)
        DonDatTour.objects.filter(pk=booked.data["id"]).update(trang_thai="DA_XAC_NHAN")
        preview = self.client.get(f"{self.url}{booked.data['id']}/cancel/", **self.auth)
        self.assertEqual(quote.data["phi_huy_neu_huy_hom_nay"]["phi_huy"], preview.data["phi_huy"])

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

    def test_tu_huy_don_qua_han_khi_ngay_khoi_hanh_la_hom_nay(self):
        ma_don = self.dat(30, 25)
        hom_nay = timezone.localdate()
        luc_nay = timezone.now()
        LichKhoiHanh.objects.filter(pk=self.lkh.pk).update(
            ngay_khoi_hanh=hom_nay,
            ngay_ket_thuc=hom_nay + timedelta(days=2),
        )
        DonDatTour.objects.filter(pk=ma_don).update(
            han_giu_cho=luc_nay - timedelta(minutes=1)
        )

        self.assertEqual(services.huy_don_qua_han(), 1)

        don = DonDatTour.objects.get(pk=ma_don)
        self.lkh.refresh_from_db()
        self.assertEqual(don.trang_thai, DonDatTour.TrangThai.DA_HUY)
        self.assertEqual(don.phi_huy, 0)
        self.assertEqual(don.so_tien_hoan, 0)
        self.assertEqual(self.lkh.so_cho_da_dat, 0)
        self.assertFalse(HoanTien.objects.filter(don_id=ma_don).exists())


@override_settings(VNPAY_TMN_CODE="TESTCODE", VNPAY_HASH_SECRET="khoa-bi-mat-chi-de-test")
class VNPayAPITest(DatTourBase):
    """Giả lập VNPay: tự ký tham số trả về bằng cùng khoá test."""

    def setUp(self):
        super().setUp()
        r = self.client.post(self.url, self.du_lieu(30), format="json", **self.auth)
        self.don_id = r.data["id"]

    def tao_url(self):
        r = self.client.post(f"{self.url}{self.don_id}/vnpay/", format="json",
                             HTTP_ORIGIN="http://localhost:3000", **self.auth)
        self.assertEqual(r.status_code, status.HTTP_200_OK, r.data)
        return dict(parse_qsl(urlparse(r.data["payment_url"]).query))

    def vnpay_tra_ve(self, gui_di, ma="00", so_tien=None):
        p = {
            "vnp_TmnCode": "TESTCODE",
            "vnp_TxnRef": gui_di["vnp_TxnRef"],
            "vnp_Amount": so_tien or gui_di["vnp_Amount"],
            "vnp_ResponseCode": ma,
            "vnp_TransactionStatus": ma,
            "vnp_TransactionNo": "14000001",
            "vnp_BankCode": "NCB",
            "vnp_OrderInfo": gui_di["vnp_OrderInfo"],
            "vnp_PayDate": "20261130120000",
        }
        p["vnp_SecureHash"] = vnpay.ky(p)
        return p

    def test_url_thanh_toan_dung_chu_ky_so_tien_va_return_url(self):
        p = self.tao_url()
        self.assertEqual(p["vnp_Amount"], "200000000")  # 2.000.000đ x 100
        self.assertEqual(p["vnp_ReturnUrl"], "http://localhost:3000/payment/vnpay-return")
        self.assertTrue(vnpay.kiem_tra_chu_ky(p))
        self.assertEqual(ThanhToan.objects.get().trang_thai, "DANG_XU_LY")

    def test_thanh_toan_thanh_cong_xac_nhan_don_va_goi_lai_khong_sao(self):
        ket_qua = self.vnpay_tra_ve(self.tao_url())
        r = self.client.get("/api/bookings/vnpay/ipn/", ket_qua)
        self.assertEqual(r.data["RspCode"], "00")
        self.assertEqual(DonDatTour.objects.get(pk=self.don_id).trang_thai, "DA_XAC_NHAN")
        # trình duyệt quay về sau IPN -> vẫn báo thành công, IPN gọi lại -> "02"
        r = self.client.get("/api/bookings/vnpay/return/", ket_qua)
        self.assertTrue(r.data["thanh_cong"])
        self.assertEqual(self.client.get("/api/bookings/vnpay/ipn/", ket_qua).data["RspCode"], "02")

    def test_khach_huy_giao_dich_don_van_cho_thanh_toan(self):
        ket_qua = self.vnpay_tra_ve(self.tao_url(), ma="24")
        r = self.client.get("/api/bookings/vnpay/return/", ket_qua)
        self.assertFalse(r.data["thanh_cong"])
        self.assertEqual(r.data["thong_bao"], "Bạn đã huỷ giao dịch.")
        self.assertEqual(DonDatTour.objects.get(pk=self.don_id).trang_thai, "CHO_THANH_TOAN")
        self.assertEqual(ThanhToan.objects.get().trang_thai, "THAT_BAI")
        self.tao_url()  # còn hạn giữ chỗ -> thanh toán lại được

    def test_sua_so_tien_hoac_sai_chu_ky_bi_tu_choi(self):
        gui_di = self.tao_url()
        gia_mao = self.vnpay_tra_ve(gui_di)
        gia_mao["vnp_Amount"] = "100"  # sửa số tiền nhưng giữ chữ ký cũ
        ipn = "/api/bookings/vnpay/ipn/"
        self.assertEqual(self.client.get(ipn, gia_mao).data["RspCode"], "97")
        sai_tien = self.vnpay_tra_ve(gui_di, so_tien="100")  # chữ ký đúng nhưng sai số tiền
        self.assertEqual(self.client.get(ipn, sai_tien).data["RspCode"], "04")
        self.assertEqual(DonDatTour.objects.get(pk=self.don_id).trang_thai, "CHO_THANH_TOAN")

    def test_khong_thanh_toan_don_nguoi_khac_hoac_don_da_huy(self):
        _, auth2 = dang_nhap("khac@kt.vn")
        r = self.client.post(f"{self.url}{self.don_id}/vnpay/", format="json", **auth2)
        self.assertEqual(r.status_code, status.HTTP_404_NOT_FOUND)
        huy = f"{self.url}{self.don_id}/cancel/"
        self.client.post(huy, {"ly_do": "x"}, format="json", **self.auth)
        r = self.client.post(f"{self.url}{self.don_id}/vnpay/", format="json", **self.auth)
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)

    def test_thanh_toan_den_sau_tu_huy_tao_khoan_cho_hoan(self):
        payment_url = self.tao_url()
        don = DonDatTour.objects.get(pk=self.don_id)
        today = services.ngay_hom_nay_viet_nam()
        MaGiamGia.objects.create(
            ma="LATE10",
            loai=MaGiamGia.Loai.PHAN_TRAM,
            gia_tri=10,
            ngay_bat_dau=today - timedelta(days=1),
            ngay_ket_thuc=today + timedelta(days=1),
        )
        coupon = MaGiamGia.objects.get(ma="LATE10")
        don.ma_giam_gia = coupon
        don.save(update_fields=["ma_giam_gia"])
        MaGiamGia.objects.filter(pk=coupon.pk).update(so_luot_da_dung=1)
        DonDatTour.objects.filter(pk=self.don_id).update(
            han_giu_cho=timezone.now() - timedelta(minutes=1)
        )
        self.assertEqual(services.huy_don_qua_han(), 1)
        result = self.vnpay_tra_ve(payment_url)
        response = self.client.get("/api/bookings/vnpay/ipn/", result)
        self.assertEqual(response.data["RspCode"], "00")
        refund = HoanTien.objects.get(don_id=self.don_id)
        self.assertEqual(refund.trang_thai, HoanTien.TrangThai.CHO_HOAN)
        self.assertEqual(refund.so_tien, 2_000_000)
        coupon.refresh_from_db()
        self.assertEqual(coupon.so_luot_da_dung, 1)
        with self.assertRaises(ValidationError):
            services.tinh_tien_giam("LATE10", Decimal("2000000"), self.khach)

    def test_late_payment_expands_existing_refund_to_full_amount(self):
        payment_url = self.tao_url()
        DonDatTour.objects.filter(pk=self.don_id).update(
            han_giu_cho=timezone.now() - timedelta(minutes=1)
        )
        services.huy_don_qua_han()
        HoanTien.objects.create(don_id=self.don_id, so_tien=1_000_000)
        response = self.client.get(
            "/api/bookings/vnpay/ipn/", self.vnpay_tra_ve(payment_url)
        )
        self.assertEqual(response.data["RspCode"], "00")
        self.assertEqual(HoanTien.objects.get(don_id=self.don_id).so_tien, 2_000_000)

    @override_settings(VNPAY_HASH_SECRET="")
    def test_chua_cau_hinh_khoa_bao_loi_ro_rang(self):
        r = self.client.post(f"{self.url}{self.don_id}/vnpay/", format="json", **self.auth)
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("chưa cấu hình VNPay", r.data["detail"])


class AdminDonAPITest(DatTourBase):
    """Quản trị viên: xem/lọc mọi đơn, xác nhận đã thu tiền, đánh dấu hoàn thành."""

    def setUp(self):
        super().setUp()
        _, self.admin = dang_nhap("admin@kt.vn", vai_tro="QUAN_TRI")
        self.ck = self.client.post(
            self.url, self.du_lieu(30, phuong_thuc_tt="CHUYEN_KHOAN"), format="json", **self.auth
        ).data["id"]
        self.vp = self.client.post(
            self.url, self.du_lieu(25, ho_ten_lien_he="Trần Thị B", phuong_thuc_tt="VAN_PHONG"),
            format="json", **self.auth,
        ).data["id"]

    def test_admin_xem_moi_don_loc_va_tim_kiem(self):
        _, khac = dang_nhap("khac@kt.vn")
        self.assertEqual(len(self.client.get(self.url, **khac).data), 0)  # khách khác: 0 đơn
        self.assertEqual(len(self.client.get(self.url, **self.admin).data), 2)
        r = self.client.get(self.url, {"q": "trần thị"}, **self.admin)
        self.assertEqual([d["id"] for d in r.data], [self.vp])
        r = self.client.get(self.url, {"q": f"#{self.ck}"}, **self.admin)
        self.assertEqual([d["id"] for d in r.data], [self.ck])
        r = self.client.get(self.url, {"trang_thai": "DA_XAC_NHAN"}, **self.admin)
        self.assertEqual(len(r.data), 0)
        self.assertEqual(r.status_code, status.HTTP_200_OK)

    def test_xac_nhan_thanh_toan(self):
        url = f"{self.url}{self.ck}/confirm-payment/"
        # khách thường không tự xác nhận được
        self.assertEqual(self.client.post(url, {}, format="json", **self.auth).status_code, 403)
        r = self.client.post(url, {"ma_giao_dich": "CK-0001"}, format="json", **self.admin)
        self.assertEqual(r.status_code, status.HTTP_200_OK, r.data)
        self.assertEqual(r.data["trang_thai"], "DA_XAC_NHAN")
        self.assertEqual(r.data["thanh_toan"][0]["trang_thai"], "THANH_CONG")
        self.assertEqual(r.data["thanh_toan"][0]["so_tien"], 2_000_000)
        # xác nhận lần 2 -> lỗi; trùng mã giao dịch ở đơn khác -> lỗi
        self.assertEqual(self.client.post(url, {}, format="json", **self.admin).status_code, 400)
        r = self.client.post(f"{self.url}{self.vp}/confirm-payment/", {"ma_giao_dich": "CK-0001"},
                             format="json", **self.admin)
        self.assertEqual(r.status_code, 400)
        self.assertIn("ma_giao_dich", r.data)
        # đơn đã thanh toán -> huỷ sẽ tính phí (40 ngày trước khởi hành -> 0%)
        phi = self.client.get(f"{self.url}{self.ck}/cancel/", **self.admin).data
        self.assertTrue(phi["da_thanh_toan"])

    def test_hoan_thanh_chi_sau_khi_khoi_hanh(self):
        self.client.post(f"{self.url}{self.ck}/confirm-payment/", {}, format="json", **self.admin)
        url = f"{self.url}{self.ck}/complete/"
        r = self.client.post(url, format="json", **self.admin)
        self.assertEqual(r.status_code, 400)  # tour còn 40 ngày mới đi
        self.lkh.ngay_khoi_hanh = date.today() - timedelta(days=3)
        self.lkh.ngay_ket_thuc = date.today() - timedelta(days=1)
        self.lkh.save()
        r = self.client.post(url, format="json", **self.admin)
        self.assertEqual(r.data["trang_thai"], "HOAN_THANH")
        # đơn chưa thanh toán thì không hoàn thành được
        r = self.client.post(f"{self.url}{self.vp}/complete/", format="json", **self.admin)
        self.assertEqual(r.status_code, 400)

    def test_confirm_payment_rejected_after_departure(self):
        self.lkh.ngay_khoi_hanh = date.today() - timedelta(days=1)
        self.lkh.save(update_fields=["ngay_khoi_hanh"])
        response = self.client.post(
            f"{self.url}{self.ck}/confirm-payment/", {}, format="json", **self.admin
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("không thể xác nhận thanh toán", str(response.data))

    def test_expired_confirmed_orders_auto_complete_lazily(self):
        self.client.post(
            f"{self.url}{self.ck}/confirm-payment/", {}, format="json", **self.admin
        )
        self.lkh.ngay_khoi_hanh = date.today() - timedelta(days=3)
        self.lkh.ngay_ket_thuc = date.today() - timedelta(days=1)
        self.lkh.save(update_fields=["ngay_khoi_hanh", "ngay_ket_thuc"])
        services.huy_don_qua_han()
        self.assertEqual(
            DonDatTour.objects.get(pk=self.ck).trang_thai,
            DonDatTour.TrangThai.HOAN_THANH,
        )


class ThongKeAPITest(DatTourBase):
    """Thống kê: tiền thu - tiền hoàn, theo tháng, top tour, chỉ admin xem được."""

    def setUp(self):
        super().setUp()
        _, self.admin = dang_nhap("admin@kt.vn", vai_tro="QUAN_TRI")

    def dat_va_thu_tien(self, *tuoi):
        don = self.client.post(self.url, self.du_lieu(*tuoi, phuong_thuc_tt="VAN_PHONG"),
                               format="json", **self.auth).data["id"]
        self.client.post(f"{self.url}{don}/confirm-payment/", {}, format="json", **self.admin)
        return don

    def test_khach_khong_xem_duoc(self):
        r = self.client.get("/api/bookings/stats/", **self.auth)
        self.assertEqual(r.status_code, status.HTTP_403_FORBIDDEN)

    def test_tien_thu_tru_tien_hoan(self):
        self.dat_va_thu_tien(30)          # thu 2.000.000
        don2 = self.dat_va_thu_tien(30, 8)  # thu 2.000.000 + 1.500.000 = 3.500.000
        # còn 40 ngày -> phí huỷ 0%, hoàn đủ 3.500.000
        self.client.post(f"{self.url}{don2}/cancel/", {"ly_do": "x"}, format="json", **self.admin)
        self.client.post(self.url, self.du_lieu(25), format="json", **self.auth)  # chưa trả tiền

        r = self.client.get("/api/bookings/stats/", **self.admin)
        self.assertEqual(r.status_code, status.HTTP_200_OK, r.data)
        d = r.data
        self.assertEqual(d["tien_thu"], 5_500_000)
        self.assertEqual(d["tien_hoan"], 3_500_000)
        self.assertEqual(d["doanh_thu"], 2_000_000)
        self.assertEqual(d["so_don"], 3)
        self.assertEqual(d["so_khach"], 2)  # đơn huỷ không tính khách
        self.assertEqual(d["theo_trang_thai"],
                         {"DA_XAC_NHAN": 1, "DA_HUY": 1, "CHO_THANH_TOAN": 1})
        self.assertEqual(d["theo_phuong_thuc"], {"VAN_PHONG": 5_500_000})
        self.assertEqual(len(d["theo_thang"]), 12)
        thang_nay = d["theo_thang"][-1]
        self.assertEqual((thang_nay["tien_thu"], thang_nay["doanh_thu"], thang_nay["so_don"]),
                         (5_500_000, 2_000_000, 3))
        self.assertEqual(d["top_tour"][0]["tien_thu"], 5_500_000)
        self.assertEqual(d["top_tour"][0]["so_don"], 2)

    def test_loc_theo_khoang_ngay(self):
        self.dat_va_thu_tien(30)
        r = self.client.get("/api/bookings/stats/", {"tu": "2020-01-01", "den": "2020-03-31"},
                            **self.admin)
        self.assertEqual((r.data["tien_thu"], len(r.data["theo_thang"])), (0, 3))
        r = self.client.get("/api/bookings/stats/", {"tu": "2026-12-31", "den": "2026-01-01"},
                            **self.admin)
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)


class DanhGiaAPITest(DatTourBase):
    """Đánh giá: chỉ đơn hoàn thành, 1 lần/đơn, chính chủ; trang tour hiện điểm trung bình."""

    def setUp(self):
        super().setUp()
        self.khach.ho_ten = "Nguyễn Văn An"
        self.khach.save()
        _, self.admin = dang_nhap("admin@kt.vn", vai_tro="QUAN_TRI")
        self.don = self.client.post(self.url, self.du_lieu(30, phuong_thuc_tt="VAN_PHONG"),
                                    format="json", **self.auth).data["id"]
        self.url_dg = f"{self.url}{self.don}/review/"

    def hoan_thanh(self):
        self.client.post(f"{self.url}{self.don}/confirm-payment/", {}, format="json", **self.admin)
        self.lkh.ngay_khoi_hanh = date.today() - timedelta(days=5)
        self.lkh.ngay_ket_thuc = date.today() - timedelta(days=3)
        self.lkh.save()
        self.client.post(f"{self.url}{self.don}/complete/", format="json", **self.admin)

    def test_chua_hoan_thanh_thi_khong_danh_gia_duoc(self):
        r = self.client.post(self.url_dg, {"so_sao": 5}, format="json", **self.auth)
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("hoàn thành", r.data["detail"])

    def test_danh_gia_va_hien_tren_trang_tour(self):
        self.hoan_thanh()
        r = self.client.post(self.url_dg, {"so_sao": 6}, format="json", **self.auth)
        self.assertEqual(r.status_code, 400)  # ngoài 1..5
        r = self.client.post(self.url_dg, {"so_sao": 4, "noi_dung": "  Đẹp, HDV vui  "},
                             format="json", **self.auth)
        self.assertEqual(r.status_code, status.HTTP_201_CREATED, r.data)
        self.assertEqual(r.data["noi_dung"], "Đẹp, HDV vui")
        # lần 2 -> lỗi; đơn trả về kèm đánh giá
        self.assertEqual(self.client.post(self.url_dg, {"so_sao": 1}, format="json",
                                          **self.auth).status_code, 400)
        self.assertEqual(self.client.get(f"{self.url}{self.don}/", **self.auth)
                         .data["danh_gia"]["so_sao"], 4)

        ma_tour = self.lkh.tour.ma_tour
        tour = self.client.get(f"/api/tours/{ma_tour}/").data
        self.assertEqual((tour["rating"], tour["review_count"]), (4.0, 1))
        ds = self.client.get(f"/api/tours/{ma_tour}/reviews/").data  # không cần đăng nhập
        self.assertEqual(ds["so_sao"][4], 1)  # phân bố số sao
        self.assertEqual(ds["results"][0]["nguoi_danh_gia"], "Nguyễn V. An")
        self.assertEqual(self.client.get("/api/tours/").data[0]["rating"], 4.0)

    def test_nguoi_khac_va_admin_khong_danh_gia_ho(self):
        self.hoan_thanh()
        _, khac = dang_nhap("khac@kt.vn")
        self.assertEqual(self.client.post(self.url_dg, {"so_sao": 1}, format="json",
                                          **khac).status_code, 404)
        self.assertEqual(self.client.post(self.url_dg, {"so_sao": 1}, format="json",
                                          **self.admin).status_code, 403)

    def test_admin_go_danh_gia(self):
        self.hoan_thanh()
        self.client.post(self.url_dg, {"so_sao": 1, "noi_dung": "spam"}, format="json", **self.auth)
        self.assertEqual(self.client.delete(self.url_dg, **self.auth).status_code, 403)
        self.assertEqual(self.client.delete(self.url_dg, **self.admin).status_code, 204)
        self.assertIsNone(self.client.get(f"/api/tours/{self.lkh.tour.ma_tour}/").data["rating"])


class NhomDuKienAPITest(DatTourBase):
    """Có gửi nhom_du_kien: ngày sinh lệch nhóm -> báo lỗi, KHÔNG tự đổi nhóm."""

    url_bg = "/api/bookings/quote/"

    def hk(self, tuoi, nhom):
        return {"ho_ten": f"Khách {tuoi}", "nhom_du_kien": nhom,
                "ngay_sinh": sinh_nam_truoc(tuoi, self.ngay_di).isoformat()}

    def test_dung_nhom_thi_bao_gia_binh_thuong(self):
        r = self.client.post(self.url_bg, {"lich_khoi_hanh": self.lkh.ma_lkh, "hanh_khach": [
            self.hk(30, "Người lớn"), self.hk(8, "Trẻ em"), self.hk(1, "Em bé")]},
            format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual((r.data["so_nguoi_lon"], r.data["so_tre_em"], r.data["so_em_be"]),
                         (1, 1, 1))

    def test_tre_em_nhap_ngay_sinh_nguoi_lon_thi_bao_loi(self):
        r = self.client.post(self.url_bg, {"lich_khoi_hanh": self.lkh.ma_lkh, "hanh_khach": [
            self.hk(30, "Người lớn"), self.hk(25, "Trẻ em")]}, format="json")
        self.assertEqual(r.status_code, 400)
        loi = str(r.data["hanh_khach"])
        self.assertIn("được chọn là Trẻ em", loi)
        self.assertIn("ứng với Người lớn (25 tuổi", loi)
        # đặt tour thật cũng bị chặn, không tạo đơn
        du_lieu = self.du_lieu(30)
        du_lieu["hanh_khach"] = [self.hk(30, "Người lớn"), self.hk(25, "Trẻ em")]
        r = self.client.post(self.url, du_lieu, format="json", **self.auth)
        self.assertEqual(r.status_code, 400)
        self.assertFalse(DonDatTour.objects.exists())

    def test_khong_gui_nhom_thi_van_tu_xep_nhu_cu(self):
        r = self.client.post(self.url_bg, {"lich_khoi_hanh": self.lkh.ma_lkh,
                                           "hanh_khach": self.hanh_khach(30, 8)}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_api_quy_tac_nhom_tuoi(self):
        r = self.client.get("/api/bookings/age-groups/")
        self.assertEqual({n["ten_nhom"]: (n["tuoi_tu"], n["tuoi_den"]) for n in r.data},
                         {"Người lớn": (12, 120), "Trẻ em": (2, 11), "Em bé": (0, 1)})


class HoanTienTest(DatTourBase):
    """Huỷ đơn đã thanh toán -> CHO_HOAN; admin trả tiền xong -> DA_HOAN."""

    def setUp(self):
        super().setUp()
        self.admin, _ = dang_nhap("admin@kt.vn", "QUAN_TRI")

    def dat_va_huy(self, da_thanh_toan):
        res = self.client.post(self.url, self.du_lieu(30), format="json", **self.auth)
        ma_don = res.data["id"]
        if da_thanh_toan:
            DonDatTour.objects.filter(pk=ma_don).update(trang_thai="DA_XAC_NHAN")
        services.huy_don(ma_don, "Bận việc")
        return ma_don

    def test_huy_don_da_thanh_toan_tao_dong_cho_hoan(self):
        ma_don = self.dat_va_huy(da_thanh_toan=True)
        hoan_tien = HoanTien.objects.get(don_id=ma_don)
        self.assertEqual(hoan_tien.trang_thai, HoanTien.TrangThai.CHO_HOAN)
        self.assertEqual(hoan_tien.so_tien, 2_000_000)  # còn 40 ngày -> hoàn 100%

    def test_huy_don_chua_thanh_toan_khong_tao_hoan_tien(self):
        ma_don = self.dat_va_huy(da_thanh_toan=False)
        self.assertFalse(HoanTien.objects.filter(don_id=ma_don).exists())

    def test_admin_xac_nhan_da_hoan(self):
        ma_don = self.dat_va_huy(da_thanh_toan=True)
        services.xac_nhan_da_hoan(ma_don, self.admin, "CHUYEN_KHOAN", "  FT2612 ")
        hoan_tien = HoanTien.objects.get(don_id=ma_don)
        self.assertEqual(hoan_tien.trang_thai, HoanTien.TrangThai.DA_HOAN)
        self.assertEqual(hoan_tien.ma_giao_dich, "FT2612")
        self.assertEqual(hoan_tien.nguoi_xu_ly, self.admin)
        self.assertIsNotNone(hoan_tien.ngay_hoan)

    def test_khong_hoan_2_lan_va_khong_hoan_don_khong_can_hoan(self):
        ma_don = self.dat_va_huy(da_thanh_toan=True)
        services.xac_nhan_da_hoan(ma_don, self.admin, "TIEN_MAT")
        with self.assertRaisesMessage(ValidationError, "đã được hoàn tiền"):
            services.xac_nhan_da_hoan(ma_don, self.admin, "TIEN_MAT")
        ma_don_mien_phi = self.dat_va_huy(da_thanh_toan=False)
        with self.assertRaisesMessage(ValidationError, "không có khoản tiền"):
            services.xac_nhan_da_hoan(ma_don_mien_phi, self.admin, "TIEN_MAT")

    def test_tu_choi_ma_giao_dich_da_dung_o_khoan_hoan_khac(self):
        don_thu_nhat = self.dat_va_huy(da_thanh_toan=True)
        don_thu_hai = self.dat_va_huy(da_thanh_toan=True)
        services.xac_nhan_da_hoan(don_thu_nhat, self.admin, "CHUYEN_KHOAN", "FT-TRUNG")

        with self.assertRaisesMessage(ValidationError, "đã được dùng cho khoản hoàn tiền khác"):
            services.xac_nhan_da_hoan(
                don_thu_hai, self.admin, "CHUYEN_KHOAN", "  FT-TRUNG  "
            )


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    FRONTEND_URL="https://kt-travel.test",
)
class BookingEmailTest(DatTourBase):
    class InlineThread:
        def __init__(self, target, args, daemon):
            if not daemon:
                raise AssertionError("Email worker must run as a daemon thread.")
            self.target = target
            self.args = args

        def start(self):
            self.target(*self.args)

    def setUp(self):
        super().setUp()
        self.thread_patcher = patch("bookings.emails.Thread", self.InlineThread)
        self.thread_patcher.start()
        self.addCleanup(self.thread_patcher.stop)

    def tao_don(self, **them):
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            response = self.client.post(
                self.url, self.du_lieu(30, **them), format="json", **self.auth
            )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(len(callbacks), 1)
        don_id = response.data["id"]
        mail.outbox.clear()
        return don_id

    def test_booking_email_has_trip_details_recipient_and_transaction_link(self):
        self.lkh.gio_tap_trung = time(6, 30)
        self.lkh.diem_tap_trung = "Bến xe Miền Đông"
        self.lkh.save(update_fields=["gio_tap_trung", "diem_tap_trung"])

        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            response = self.client.post(self.url, self.du_lieu(30), format="json", **self.auth)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(len(callbacks), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["a@gmail.com"])
        self.assertIn("Đà Lạt 3N2Đ", mail.outbox[0].body)
        self.assertIn(self.ngay_di.strftime("%d/%m/%Y"), mail.outbox[0].body)
        self.assertIn("Hạn thanh toán:", mail.outbox[0].body)
        self.assertIn("Bến xe Miền Đông", mail.outbox[0].body)
        self.assertIn("2.000.000 đ", mail.outbox[0].body)
        self.assertIn("/transaction/", mail.outbox[0].body)
        self.assertEqual(mail.outbox[0].alternatives[0][1], "text/html")

    def test_booking_email_falls_back_to_account_email(self):
        don = DonDatTour.objects.get(pk=self.tao_don())
        don.email_lien_he = ""

        emails.gui_email_dat_tour(don)

        self.assertEqual(mail.outbox[0].to, [self.khach.email])

    def test_vnpay_ipn_and_return_send_one_paid_email(self):
        don_id = self.tao_don()
        don = DonDatTour.objects.get(pk=don_id)
        tt = ThanhToan.objects.create(
            don=don,
            so_tien=don.tong_tien,
            phuong_thuc=DonDatTour.PhuongThuc.VNPAY,
            ma_giao_dich="EMAIL-TEST-TXN",
        )
        result = {
            "vnp_TxnRef": tt.ma_giao_dich,
            "vnp_Amount": str(int(tt.so_tien) * 100),
            "vnp_ResponseCode": "00",
            "vnp_TransactionStatus": "00",
        }

        with patch("bookings.vnpay.kiem_tra_chu_ky", return_value=True):
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                ipn = self.client.get("/api/bookings/vnpay/ipn/", result)
                returned = self.client.get("/api/bookings/vnpay/return/", result)
                repeated_ipn = self.client.get("/api/bookings/vnpay/ipn/", result)

        self.assertEqual(ipn.data["RspCode"], "00")
        self.assertTrue(returned.data["thanh_cong"])
        self.assertEqual(repeated_ipn.data["RspCode"], "02")
        self.assertEqual(len(callbacks), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["a@gmail.com"])
        self.assertIn("thanh toán thành công", mail.outbox[0].body)
        self.assertIn("2.000.000 đ", mail.outbox[0].body)

    def test_admin_payment_confirmation_sends_one_paid_email(self):
        don_id = self.tao_don(phuong_thuc_tt="CHUYEN_KHOAN")
        _, admin = dang_nhap("admin-booking-email@kt.vn", "QUAN_TRI")

        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            response = self.client.post(
                f"{self.url}{don_id}/confirm-payment/",
                {"ma_giao_dich": "BANK-EMAIL-1"},
                format="json",
                **admin,
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(len(callbacks), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["a@gmail.com"])
        self.assertIn("/transaction/", mail.outbox[0].body)

    def test_cancel_and_refund_confirmation_send_each_event_once(self):
        don_id = self.tao_don()
        DonDatTour.objects.filter(pk=don_id).update(trang_thai="DA_XAC_NHAN")

        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            services.huy_don(don_id, "Customer cancellation")

        self.assertEqual(len(callbacks), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["a@gmail.com"])
        self.assertIn("Customer cancellation", mail.outbox[0].body)
        self.assertIn("2.000.000 đ", mail.outbox[0].body)
        self.assertIn("Khoản hoàn đang chờ xử lý", mail.outbox[0].body)
        admin, _ = dang_nhap("refund-booking-email@kt.vn", "QUAN_TRI")

        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            services.xac_nhan_da_hoan(
                don_id, admin, "CHUYEN_KHOAN", "REFUND-EMAIL-1"
            )

        self.assertEqual(len(callbacks), 1)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[1].to, ["a@gmail.com"])
        self.assertIn("2.000.000 đ", mail.outbox[1].body)
        self.assertIn("Chuyển khoản", mail.outbox[1].body)
        self.assertIn("REFUND-EMAIL-1", mail.outbox[1].body)

    def test_expired_order_email_explains_automatic_cancellation(self):
        don_id = self.tao_don()
        DonDatTour.objects.filter(pk=don_id).update(
            han_giu_cho=timezone.now() - timedelta(minutes=1)
        )

        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            self.assertEqual(services.huy_don_qua_han(), 1)

        self.assertEqual(len(callbacks), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("đã bị huỷ do quá hạn thanh toán", mail.outbox[0].body)

    def test_smtp_failure_does_not_fail_booking_request(self):
        with patch("bookings.emails.EmailMultiAlternatives.send", side_effect=OSError):
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(
                    self.url, self.du_lieu(30), format="json", **self.auth
                )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(DonDatTour.objects.count(), 1)

    @override_settings(ANYMAIL={"BREVO_API_KEY": "test-api-key"})
    def test_provider_failure_logs_status_without_api_key(self):
        error = TestAnymailError(
            401,
            SimpleNamespace(text="Rejected key=test-api-key"),
        )
        email = Mock()
        email.send.side_effect = error

        with self.assertLogs("bookings.emails", level="ERROR") as logs:
            emails._gui_email(email, "dat_tour", 17)

        self.assertIn("status_code=401", logs.output[0])
        self.assertNotIn("test-api-key", logs.output[0])


class APIThongTinChuyenDiTest(DatTourBase):
    def setUp(self):
        super().setUp()
        self.admin, self.admin_auth = dang_nhap("admin@kt.vn", "QUAN_TRI")

    def phan_cong_url(self):
        return f"/api/tours/departures/{self.lkh.ma_lkh}/staff/"

    def tao_don_cho_hoan(self):
        response = self.client.post(
            self.url, self.du_lieu(30), format="json", **self.auth
        )
        don_id = response.data["id"]
        DonDatTour.objects.filter(pk=don_id).update(trang_thai="DA_XAC_NHAN")
        services.huy_don(don_id, "Đổi kế hoạch")
        return don_id

    def test_hdv_khong_duoc_phan_cong_hai_chuyen_trung_ngay(self):
        nv = NhanVien.objects.create(ten_nv="HDV Một", so_dien_thoai="0907111222")
        tour2 = Tour.objects.create(
            ten_tour="Sa Pa 3N2Đ", gia_co_ban=2_000_000, so_ngay=3, so_dem=2,
            diem_khoi_hanh="Hà Nội", diem_den="Sa Pa",
        )
        def chuyen(cach_ngay):  # noqa: E306
            di = self.ngay_di + timedelta(days=cach_ngay)
            return LichKhoiHanh.objects.create(
                tour=tour2, ngay_khoi_hanh=di, ngay_ket_thuc=di + timedelta(days=2),
                gia_nguoi_lon=2_000_000, tong_so_cho=5,
            )
        trung, sat_ngay, khong_trung = chuyen(1), chuyen(2), chuyen(3)

        def gan(lkh, vai_tro):
            return self.client.post(
                f"/api/tours/departures/{lkh.ma_lkh}/staff/",
                {"ma_nv": nv.ma_nv, "vai_tro": vai_tro}, format="json", **self.admin_auth,
            )

        self.assertEqual(gan(self.lkh, "HUONG_DAN_VIEN").status_code, 201)
        bi_chan = gan(trung, "HUONG_DAN_VIEN")
        self.assertEqual(bi_chan.status_code, 400)
        self.assertIn("trùng ngày", bi_chan.data["detail"])
        self.assertIn("Đà Lạt 3N2Đ", bi_chan.data["detail"])
        # ngày về của chuyến cũ = ngày đi của chuyến mới -> vẫn trùng
        self.assertEqual(gan(sat_ngay, "HUONG_DAN_VIEN").status_code, 400)
        # đang đi làm HDV thì cũng không giám sát chuyến khác cùng lúc
        self.assertEqual(gan(trung, "GIAM_SAT").status_code, 400)
        self.assertEqual(gan(khong_trung, "HUONG_DAN_VIEN").status_code, 201)

        gs = NhanVien.objects.create(ten_nv="Giám sát", so_dien_thoai="0907333444")
        for lkh in (self.lkh, trung):
            r = self.client.post(
                f"/api/tours/departures/{lkh.ma_lkh}/staff/",
                {"ma_nv": gs.ma_nv, "vai_tro": "GIAM_SAT"}, format="json", **self.admin_auth,
            )
            self.assertEqual(r.status_code, 201, r.data)

        trung.trang_thai = LichKhoiHanh.TrangThai.DA_HUY
        trung.save(update_fields=["trang_thai"])
        nv2 = NhanVien.objects.create(ten_nv="HDV Hai", so_dien_thoai="0907555666")
        PhanCong.objects.create(lich_khoi_hanh=trung, nhan_vien=nv2, vai_tro="HUONG_DAN_VIEN")
        ok = self.client.post(
            f"/api/tours/departures/{self.lkh.ma_lkh}/staff/",
            {"ma_nv": nv2.ma_nv, "vai_tro": "HUONG_DAN_VIEN"}, format="json", **self.admin_auth,
        )
        self.assertEqual(ok.status_code, 201, ok.data)  # chuyến đã huỷ không tính

    def test_admin_khong_tao_trung_sdt_nhan_vien(self):
        tao = lambda ten, sdt: self.client.post(  # noqa: E731
            "/api/staff/", {"ten_nv": ten, "so_dien_thoai": sdt},
            format="json", **self.admin_auth,
        )
        dau = tao("Nhân viên A", "0907000001")
        trung = tao("Nhân viên B", "0907 000 001")
        self.assertEqual(dau.status_code, status.HTTP_201_CREATED, dau.data)
        self.assertEqual(trung.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("so_dien_thoai", trung.data)
        sua = self.client.patch(
            f"/api/staff/{dau.data['ma_nv']}/", {"so_dien_thoai": "0907000001"},
            format="json", **self.admin_auth,
        )
        self.assertEqual(sua.status_code, status.HTTP_200_OK, sua.data)

    def test_khach_khong_duoc_quan_ly_nhan_vien_phan_cong_hoac_hoan_tien(self):
        staff = self.client.get("/api/staff/", **self.auth)
        create_staff = self.client.post(
            "/api/staff/",
            {"ten_nv": "Nhân viên thử", "so_dien_thoai": "0901000001"},
            format="json",
            **self.auth,
        )
        assignments = self.client.get(self.phan_cong_url(), **self.auth)
        create_assignment = self.client.post(
            self.phan_cong_url(),
            {"ma_nv": 1, "vai_tro": "HUONG_DAN_VIEN"},
            format="json",
            **self.auth,
        )
        refund = self.client.post(
            f"/api/bookings/{self.tao_don_cho_hoan()}/refund/",
            {"phuong_thuc": "TIEN_MAT"},
            format="json",
            **self.auth,
        )
        self.assertEqual(staff.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(create_staff.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(assignments.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(create_assignment.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(refund.status_code, status.HTTP_403_FORBIDDEN)

    def test_phan_cong_trung_va_nhan_vien_nghi_viec_tra_400(self):
        nhan_vien = NhanVien.objects.create(
            ten_nv="Nhân viên đang làm", so_dien_thoai="0901000001"
        )
        payload = {"ma_nv": nhan_vien.pk, "vai_tro": "HUONG_DAN_VIEN"}
        first = self.client.post(
            self.phan_cong_url(), payload, format="json", **self.admin_auth
        )
        duplicate = self.client.post(
            self.phan_cong_url(), payload, format="json", **self.admin_auth
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)

        da_nghi = NhanVien.objects.create(
            ten_nv="Nhân viên nghỉ", so_dien_thoai="0901000002",
            trang_thai=NhanVien.TrangThai.NGHI_VIEC,
        )
        payload["ma_nv"] = da_nghi.pk
        response = self.client.post(
            self.phan_cong_url(), payload, format="json", **self.admin_auth
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_khong_cho_xoa_nhan_vien(self):
        nhan_vien = NhanVien.objects.create(
            ten_nv="Nhân viên thử", so_dien_thoai="0901000001"
        )
        response = self.client.delete(
            f"/api/staff/{nhan_vien.pk}/", **self.admin_auth
        )
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_api_xac_nhan_hoan_tien_mot_lan(self):
        don_id = self.tao_don_cho_hoan()
        url = f"/api/bookings/{don_id}/refund/"
        payload = {"phuong_thuc": "CHUYEN_KHOAN", "ma_giao_dich": "FT123"}
        first = self.client.post(url, payload, format="json", **self.admin_auth)
        second = self.client.post(url, payload, format="json", **self.admin_auth)
        self.assertEqual(first.status_code, status.HTTP_200_OK, first.data)
        self.assertEqual(first.data["trang_thai"], HoanTien.TrangThai.DA_HOAN)
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)

class NhanVienChoKhachTest(DatTourBase):
    """Khách chỉ thấy nhân viên đi tour khi còn <= SO_NGAY_HIEN_NHAN_VIEN ngày (mặc định 3)."""

    def setUp(self):
        super().setUp()
        self.hdv = NhanVien.objects.create(ten_nv="Nguyễn Văn A", so_dien_thoai="0901000001")
        PhanCong.objects.create(
            lich_khoi_hanh=self.lkh, nhan_vien=self.hdv, vai_tro=PhanCong.VaiTro.HUONG_DAN_VIEN
        )

    def test_con_xa_ngay_khoi_hanh_thi_chua_hien(self):
        hom_nay = self.ngay_di - timedelta(days=4)
        self.assertEqual(services.nhan_vien_cho_khach(self.lkh, hom_nay), [])

    def test_con_3_ngay_thi_hien_ten_va_sdt(self):
        hom_nay = self.ngay_di - timedelta(days=3)
        phan_cong = services.nhan_vien_cho_khach(self.lkh, hom_nay)
        self.assertEqual([p.nhan_vien.ten_nv for p in phan_cong], ["Nguyễn Văn A"])

    def test_admin_doi_so_ngay_trong_tham_so(self):
        ThamSo.objects.update_or_create(
            ten_tham_so="SO_NGAY_HIEN_NHAN_VIEN", defaults={"gia_tri": "7"}
        )
        hom_nay = self.ngay_di - timedelta(days=7)
        self.assertEqual(len(services.nhan_vien_cho_khach(self.lkh, hom_nay)), 1)

    def test_nguong_am_va_qua_14_dung_mac_dinh_3_ngay(self):
        for gia_tri in ("-1", "999"):
            with self.subTest(gia_tri=gia_tri):
                ThamSo.objects.update_or_create(
                    ten_tham_so="SO_NGAY_HIEN_NHAN_VIEN",
                    defaults={"gia_tri": gia_tri},
                )
                self.assertEqual(
                    len(services.nhan_vien_cho_khach(
                        self.lkh, self.ngay_di - timedelta(days=3)
                    )),
                    1,
                )
                self.assertEqual(
                    services.nhan_vien_cho_khach(
                        self.lkh, self.ngay_di - timedelta(days=4)
                    ),
                    [],
                )

    def test_trong_chuyen_hien_nhan_vien_sau_ngay_ket_thuc_thi_an(self):
        self.assertEqual(
            len(services.nhan_vien_cho_khach(self.lkh, self.lkh.ngay_ket_thuc)), 1
        )
        self.assertEqual(
            services.nhan_vien_cho_khach(
                self.lkh, self.lkh.ngay_ket_thuc + timedelta(days=1)
            ),
            [],
        )

    def test_don_da_huy_khong_tra_ve_nhan_vien(self):
        hom_nay = services.ngay_hom_nay_viet_nam()
        ngay_di = hom_nay + timedelta(days=2)
        LichKhoiHanh.objects.filter(pk=self.lkh.pk).update(
            ngay_khoi_hanh=ngay_di,
            ngay_ket_thuc=ngay_di + timedelta(days=2),
        )
        response = self.client.post(
            self.url, self.du_lieu(30), format="json", **self.auth
        )
        don_id = response.data["id"]
        LuuTru.objects.create(
            lich_khoi_hanh=self.lkh,
            dem_thu=1,
            ten_khach_san="Hotel A",
            dia_chi="Address A",
        )
        services.huy_don(don_id, "Khách đổi kế hoạch")

        detail = self.client.get(f"{self.url}{don_id}/", **self.auth)

        self.assertEqual(detail.status_code, status.HTTP_200_OK, detail.data)
        self.assertEqual(detail.data["trang_thai"], DonDatTour.TrangThai.DA_HUY)
        self.assertEqual(detail.data["nhan_vien"], [])
        self.assertEqual(detail.data["luu_tru"], [])

    def test_chi_tiet_don_hien_thi_khach_san_theo_dem_va_ngay(self):
        response = self.client.post(
            self.url, self.du_lieu(30), format="json", **self.auth
        )
        don_id = response.data["id"]
        LuuTru.objects.create(
            lich_khoi_hanh=self.lkh,
            dem_thu=2,
            ten_khach_san="Hotel B",
            dia_chi="Address B",
        )
        LuuTru.objects.create(
            lich_khoi_hanh=self.lkh,
            dem_thu=1,
            ten_khach_san="Hotel A",
            dia_chi="Address A",
            so_dien_thoai="0901234567",
            ghi_chu="Check in with the guide",
        )

        detail = self.client.get(f"{self.url}{don_id}/", **self.auth)

        self.assertEqual(detail.status_code, status.HTTP_200_OK, detail.data)
        self.assertEqual([row["dem_thu"] for row in detail.data["luu_tru"]], [1, 2])
        self.assertEqual(
            detail.data["luu_tru"][0]["ngay"],
            self.lkh.ngay_khoi_hanh.isoformat(),
        )
        self.assertEqual(
            detail.data["luu_tru"][1]["ngay"],
            (self.lkh.ngay_khoi_hanh + timedelta(days=1)).isoformat(),
        )

    def test_mot_nhan_vien_khong_nhan_2_vai_tro_cung_chuyen(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            PhanCong.objects.create(
                lich_khoi_hanh=self.lkh, nhan_vien=self.hdv, vai_tro=PhanCong.VaiTro.GIAM_SAT
            )
