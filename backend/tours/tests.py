from datetime import date

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import TaiKhoan
from accounts.token import tao_token

from .models import LichKhoiHanh, LuuTru, NgayLe, Tour, loai_ngay_cua


def tao_tai_khoan(email, vai_tro):
    tk = TaiKhoan(email=email, ho_ten="Test", vai_tro=vai_tro)
    tk.set_mat_khau("DuLich@2026")
    tk.save()
    return {"HTTP_AUTHORIZATION": f"Bearer {tao_token(tk)}"}


class TourAPITest(APITestCase):
    url = "/api/tours/"

    def setUp(self):
        self.admin = tao_tai_khoan("admin@kt.vn", "QUAN_TRI")
        self.khach = tao_tai_khoan("khach@kt.vn", "KHACH_HANG")
        self.tour = Tour.objects.create(
            ten_tour="Đà Lạt 3N2Đ",
            gia_co_ban=2_990_000,
            so_ngay=3,
            so_dem=2,
            diem_khoi_hanh="TP. Hồ Chí Minh",
            diem_den="Đà Lạt",
        )

    def chi_tiet(self, tour=None):
        return f"{self.url}{(tour or self.tour).ma_tour}/"

    # ---------- xem ----------
    def test_ai_cung_xem_duoc_danh_sach(self):
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data), 1)
        t = res.data[0]
        self.assertEqual(t["id"], self.tour.ma_tour)
        self.assertEqual(t["name"], "Đà Lạt 3N2Đ")
        self.assertEqual(t["price"], 2_990_000)
        self.assertEqual(t["duration"], "3 ngày 2 đêm")
        self.assertEqual(t["departure"], "TP. Hồ Chí Minh")
        self.assertEqual(t["dates"], [])
        self.assertFalse(t["is_favorite"])

    def test_wishlist_requires_customer_and_is_idempotent(self):
        url = f"{self.url}{self.tour.pk}/favorite/"
        self.assertEqual(self.client.get(f"{self.url}favorites/").status_code, 401)
        first = self.client.post(url, **self.khach)
        second = self.client.post(url, **self.khach)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(self.tour.yeu_thich_boi.count(), 1)
        self.assertTrue(self.client.get(self.chi_tiet(), **self.khach).data["is_favorite"])
        self.assertEqual(self.client.delete(url, **self.khach).status_code, 204)
        self.assertEqual(self.client.delete(url, **self.khach).status_code, 204)
        self.assertFalse(self.tour.yeu_thich_boi.exists())

    def test_favorite_list_query_count_does_not_grow_per_tour(self):
        self.client.post(f"{self.url}{self.tour.pk}/favorite/", **self.khach)
        with CaptureQueriesContext(connection) as one:
            self.client.get(f"{self.url}favorites/", **self.khach)
        other = Tour.objects.create(
            ten_tour="Nha Trang", gia_co_ban=1_000_000, so_ngay=2, so_dem=1,
            diem_khoi_hanh="Hà Nội", diem_den="Nha Trang",
        )
        self.client.post(f"{self.url}{other.pk}/favorite/", **self.khach)
        with CaptureQueriesContext(connection) as two:
            self.client.get(f"{self.url}favorites/", **self.khach)
        self.assertEqual(len(one), len(two))

    # ---------- phân quyền ----------
    def test_chua_dang_nhap_khong_duoc_them(self):
        res = self.client.post(self.url, {"name": "X"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_khach_hang_khong_duoc_sua_xoa(self):
        res = self.client.patch(self.chi_tiet(), {"price": 1_000_000}, format="json", **self.khach)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        res = self.client.delete(self.chi_tiet(), **self.khach)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    # ---------- thêm / sửa ----------
    def test_lich_trinh_khong_vuot_so_ngay_tour(self):
        res = self.client.patch(
            f"{self.url}{self.tour.pk}/",
            {"itinerary": [{"day": 1, "title": "N1"}, {"day": 9, "title": "N9"}]},
            format="json", **self.admin,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("itinerary", res.data)
        ok = self.client.patch(
            f"{self.url}{self.tour.pk}/",
            {"duration": "9 ngày 8 đêm", "itinerary": [{"day": 9, "title": "N9"}]},
            format="json", **self.admin,
        )
        self.assertEqual(ok.status_code, status.HTTP_200_OK, ok.data)

    def test_admin_them_tour_kem_diem_tap_trung_cho_dot_moi(self):
        data = {
            "name": "Hà Giang mới", "price": 3_990_000, "duration": "4 ngày 3 đêm",
            "departure": "Hà Nội", "dates": ["2027-03-10"], "seats": 20,
            "departures": [{"date": "2027-03-10", "meeting_time": "20:30",
                            "meeting_point": "Số 1 Tràng Tiền"}],
        }
        res = self.client.post(self.url, data, format="json", **self.admin)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        lkh = Tour.objects.get(ten_tour="Hà Giang mới").lich_khoi_hanh.get()
        self.assertEqual(lkh.diem_tap_trung, "Số 1 Tràng Tiền")
        self.assertEqual(lkh.gio_tap_trung.strftime("%H:%M"), "20:30")

        cu = {"id": lkh.ma_lkh, "date": "2027-03-10", "meeting_time": "20:30",
              "meeting_point": "Số 1 Tràng Tiền"}
        moi = {"date": "2027-03-17", "meeting_time": "21:00", "meeting_point": "Bến xe Mỹ Đình"}
        res = self.client.patch(
            f"{self.url}{lkh.tour_id}/",
            {"dates": ["2027-03-10", "2027-03-17"], "departures": [cu, moi]},
            format="json", **self.admin,
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        dot_moi = LichKhoiHanh.objects.get(tour_id=lkh.tour_id, ngay_khoi_hanh=date(2027, 3, 17))
        self.assertEqual(dot_moi.diem_tap_trung, "Bến xe Mỹ Đình")

    def test_admin_them_tour_co_ngay_va_so_cho(self):
        data = {
            "name": "Phú Quốc 4N3Đ",
            "price": 5_490_000,
            "duration": "4 ngày 3 đêm",
            "departure": "Hà Nội",
            "dates": ["2026-12-20", "2026-12-01", "2026-12-01"],
            "seats": 25,
        }
        res = self.client.post(self.url, data, format="json", **self.admin)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        tour = Tour.objects.get(ten_tour="Phú Quốc 4N3Đ")
        self.assertEqual((tour.so_ngay, tour.so_dem), (4, 3))
        self.assertEqual(tour.diem_den, "Phú Quốc 4N3Đ")  # không nhập -> lấy theo tên
        lkh = list(tour.lich_khoi_hanh.all())
        self.assertEqual([x.ngay_khoi_hanh for x in lkh], [date(2026, 12, 1), date(2026, 12, 20)])
        self.assertEqual(lkh[0].ngay_ket_thuc, date(2026, 12, 4))
        self.assertEqual(lkh[0].tong_so_cho, 25)
        self.assertEqual(res.data["dates"], ["2026-12-01", "2026-12-20"])
        self.assertEqual(res.data["departures"][0]["seats_left"], 25)

    def test_duration_khong_hop_le(self):
        for sai in ["abc", "3 ngày 5 đêm"]:
            res = self.client.patch(self.chi_tiet(), {"duration": sai}, format="json", **self.admin)
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("duration", res.data)

    def test_tu_choi_gia_qua_thap(self):
        res = self.client.patch(self.chi_tiet(), {"price": 5_000}, format="json", **self.admin)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("price", res.data)

    def test_sua_thong_tin_anh_diem_noi_bat(self):
        data = {
            "airline": "VietJet",
            "description": "Ngày 1: Đón khách. Ngày 2: Tham quan.",
            "highlights": ["Hồ Xuân Hương", " ", "Chợ đêm"],
            "gallery": ["https://example.com/a.jpg", "data:image/jpeg;base64,AAAA"],
        }
        res = self.client.patch(self.chi_tiet(), data, format="json", **self.admin)
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.tour.refresh_from_db()
        self.assertEqual(self.tour.phuong_tien, "VietJet")
        self.assertEqual(self.tour.diem_noi_bat, ["Hồ Xuân Hương", "Chợ đêm"])
        self.assertEqual(self.tour.hinh_anh, "https://example.com/a.jpg")
        self.assertEqual(res.data["image"], "https://example.com/a.jpg")

    def test_tu_choi_ngay_sai_va_anh_xau(self):
        sai = {"dates": ["20/12/2026"]}
        res = self.client.patch(self.chi_tiet(), sai, format="json", **self.admin)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        res = self.client.patch(
            self.chi_tiet(), {"gallery": ["javascript:alert(1)"]}, format="json", **self.admin
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    # ---------- số chỗ ----------
    def _them_ngay(self, ngay, da_dat=0):
        return LichKhoiHanh.objects.create(
            tour=self.tour, ngay_khoi_hanh=ngay, ngay_ket_thuc=ngay,
            gia_nguoi_lon=2_990_000, tong_so_cho=20, so_cho_da_dat=da_dat,
        )

    def test_khach_hang_khong_duoc_quan_ly_khach_san_chuyen_di(self):
        lkh = self._them_ngay(date(2026, 12, 10))

        response = self.client.get(
            f"/api/tours/departures/{lkh.pk}/hotels/", **self.khach
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_thay_toan_bo_danh_sach_khach_san_va_tra_ve_thu_tu_dem(self):
        lkh = self._them_ngay(date(2026, 12, 10))
        url = f"/api/tours/departures/{lkh.pk}/hotels/"
        data = [
            {"dem_thu": 2, "ten_khach_san": "Hotel B", "dia_chi": "Address B"},
            {"dem_thu": 1, "ten_khach_san": "Hotel A", "dia_chi": "Address A"},
        ]

        first = self.client.put(url, data, format="json", **self.admin)
        replacement = [
            {"dem_thu": 1, "ten_khach_san": "Replacement", "dia_chi": "New address"}
        ]
        second = self.client.put(url, replacement, format="json", **self.admin)
        listed = self.client.get(url, **self.admin)

        self.assertEqual(first.status_code, status.HTTP_200_OK, first.data)
        self.assertEqual([row["dem_thu"] for row in first.data], [1, 2])
        self.assertEqual(second.status_code, status.HTTP_200_OK, second.data)
        self.assertEqual(second.data[0]["ten_khach_san"], "Replacement")
        self.assertEqual(listed.data, second.data)
        self.assertEqual(LuuTru.objects.filter(lich_khoi_hanh=lkh).count(), 1)

    def test_khach_san_tu_choi_dem_trung_va_vuot_so_dem_tour(self):
        lkh = self._them_ngay(date(2026, 12, 10))
        url = f"/api/tours/departures/{lkh.pk}/hotels/"
        duplicate = [
            {"dem_thu": 1, "ten_khach_san": "Hotel A", "dia_chi": "Address A"},
            {"dem_thu": 1, "ten_khach_san": "Hotel B", "dia_chi": "Address B"},
        ]
        too_many = [
            {"dem_thu": 3, "ten_khach_san": "Hotel C", "dia_chi": "Address C"}
        ]

        duplicate_response = self.client.put(
            url, duplicate, format="json", **self.admin
        )
        self.assertEqual(duplicate_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn(
            "Mỗi đêm chỉ được nhập một khách sạn (trùng đêm thứ 1).",
            str(duplicate_response.data),
        )
        too_many_response = self.client.put(
            url, too_many, format="json", **self.admin
        )
        self.assertEqual(too_many_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(LuuTru.objects.filter(lich_khoi_hanh=lkh).exists())

    def test_hien_so_cho_con_lai(self):
        self._them_ngay(date(2026, 12, 10), da_dat=18)
        res = self.client.get(self.chi_tiet())
        dep = res.data["departures"][0]
        self.assertEqual((dep["seats_total"], dep["seats_booked"], dep["seats_left"]), (20, 18, 2))

    def test_an_dot_da_huy_khoi_danh_sach_va_chi_tiet(self):
        mo = self._them_ngay(date(2026, 12, 10))
        huy = self._them_ngay(date(2026, 12, 20))
        huy.trang_thai = LichKhoiHanh.TrangThai.DA_HUY
        huy.save(update_fields=["trang_thai"])

        danh_sach = self.client.get(self.url)
        chi_tiet = self.client.get(self.chi_tiet())

        self.assertEqual(danh_sach.status_code, status.HTTP_200_OK)
        self.assertEqual(chi_tiet.status_code, status.HTTP_200_OK)
        for response in (danh_sach, chi_tiet):
            data = response.data[0] if isinstance(response.data, list) else response.data
            self.assertEqual([item["id"] for item in data["departures"]], [mo.ma_lkh])

    def test_khong_bo_duoc_ngay_da_co_khach(self):
        self._them_ngay(date(2026, 12, 10), da_dat=3)
        res = self.client.patch(self.chi_tiet(), {"dates": []}, format="json", **self.admin)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.tour.lich_khoi_hanh.count(), 1)

    def test_bo_ngay_chua_co_khach(self):
        self._them_ngay(date(2026, 12, 10))
        moi = {"dates": ["2026-12-24"]}
        res = self.client.patch(self.chi_tiet(), moi, format="json", **self.admin)
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertEqual(res.data["dates"], ["2026-12-24"])

    # ---------- xoá ----------
    def test_admin_xoa_tour_chua_ai_dat(self):
        self._them_ngay(date(2026, 12, 10))
        res = self.client.delete(self.chi_tiet(), **self.admin)
        self.assertEqual(res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Tour.objects.exists())

    def test_khong_xoa_tour_da_co_khach(self):
        self._them_ngay(date(2026, 12, 10), da_dat=1)
        res = self.client.delete(self.chi_tiet(), **self.admin)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(Tour.objects.exists())


class NgungBanTest(APITestCase):
    url = "/api/tours/"

    def setUp(self):
        self.admin = tao_tai_khoan("admin@kt.vn", "QUAN_TRI")
        self.khach = tao_tai_khoan("khach@kt.vn", "KHACH_HANG")
        chung = {"gia_co_ban": 1_000_000, "so_ngay": 2, "so_dem": 1, "diem_khoi_hanh": "Hà Nội"}
        self.dang_ban = Tour.objects.create(ten_tour="Đang bán", **chung)
        self.ngung = Tour.objects.create(ten_tour="Ngừng", trang_thai="NGUNG_BAN", **chung)

    def ten(self, res):
        return sorted(t["name"] for t in res.data)

    def test_danh_sach_cong_khai_an_tour_ngung_ban(self):
        self.assertEqual(self.ten(self.client.get(self.url)), ["Đang bán"])
        # khách thường truyền ?tat_ca=1 cũng không thấy
        res = self.client.get(self.url + "?tat_ca=1", **self.khach)
        self.assertEqual(self.ten(res), ["Đang bán"])

    def test_admin_xem_tat_ca(self):
        res = self.client.get(self.url + "?tat_ca=1", **self.admin)
        self.assertEqual(self.ten(res), ["Ngừng", "Đang bán"])
        self.assertEqual({t["name"]: t["status"] for t in res.data}["Ngừng"], "NGUNG_BAN")

    def test_van_xem_duoc_chi_tiet_tour_ngung_ban(self):
        res = self.client.get(f"{self.url}{self.ngung.ma_tour}/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_admin_doi_trang_thai(self):
        res = self.client.patch(
            f"{self.url}{self.dang_ban.ma_tour}/", {"status": "NGUNG_BAN"},
            format="json", **self.admin,
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.dang_ban.refresh_from_db()
        self.assertEqual(self.dang_ban.trang_thai, "NGUNG_BAN")
        self.assertEqual(self.ten(self.client.get(self.url)), [])


class QuocGiaTest(APITestCase):
    url = "/api/tours/"

    def setUp(self):
        self.admin = tao_tai_khoan("admin@kt.vn", "QUAN_TRI")

    def tao(self, **them):
        data = {
            "name": "Tour", "price": 1_000_000, "duration": "3 ngày 2 đêm", "departure": "Hà Nội",
        }
        data.update(them)
        return self.client.post(self.url, data, format="json", **self.admin)

    def test_mac_dinh_la_viet_nam(self):
        res = self.tao(destination="Sapa")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertEqual(res.data["country"], "Việt Nam")
        self.assertEqual(res.data["destination"], "Sapa")

    def test_tour_nuoc_ngoai(self):
        res = self.tao(destination="Tokyo", country="Nhật Bản")
        self.assertEqual(res.data["country"], "Nhật Bản")
        tour = Tour.objects.get(pk=res.data["id"])
        self.assertFalse(tour.la_trong_nuoc)
        # danh sách công khai trả về country
        ds = self.client.get(self.url).data
        self.assertEqual(ds[0]["country"], "Nhật Bản")

    def test_country_trong_thanh_viet_nam(self):
        res = self.tao(destination="Đà Nẵng", country="  ")
        self.assertEqual(res.data["country"], "Việt Nam")


class NgayLeTest(APITestCase):
    """Lịch khởi hành chạm ngày lễ -> loai_ngay = LE_TET (phí huỷ theo chính sách Lễ, Tết)."""

    url = "/api/tours/"

    def setUp(self):
        self.admin = tao_tai_khoan("admin@kt.vn", "QUAN_TRI")
        NgayLe.objects.all().delete()  # migration có thêm sẵn ngày lễ 2027 -> tự đặt cho test
        NgayLe.objects.create(ngay=date(2030, 1, 1), ten_ngay_le="Tết Dương lịch")

    def tao(self, dates, duration="3 ngày 2 đêm"):
        res = self.client.post(self.url, {
            "name": "Tour", "price": 1_000_000, "duration": duration, "departure": "Hà Nội",
            "dates": dates,
        }, format="json", **self.admin)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        return res.data

    def loai(self, tour_id):
        return {
            str(lkh.ngay_khoi_hanh): lkh.loai_ngay
            for lkh in LichKhoiHanh.objects.filter(tour_id=tour_id)
        }

    def test_cham_ngay_le_la_le_tet(self):
        # 31/12 -> 02/01 chạm 01/01 (giữa chuyến); 30/12 -> 01/01 chạm đúng ngày về; 02/01 thì không
        t = self.tao(["2029-12-31", "2029-12-30", "2030-01-02"])
        self.assertEqual(self.loai(t["id"]), {
            "2029-12-31": "LE_TET", "2029-12-30": "LE_TET", "2030-01-02": "THUONG",
        })
        holiday = {d["date"]: d["holiday"] for d in t["departures"]}
        self.assertEqual(holiday, {"2029-12-30": True, "2029-12-31": True, "2030-01-02": False})

    def test_doi_so_ngay_tinh_lai_loai_ngay(self):
        t = self.tao(["2029-12-28"], duration="2 ngày 1 đêm")  # 28 -> 29/12: ngày thường
        self.assertEqual(self.loai(t["id"])["2029-12-28"], "THUONG")
        self.client.patch(f"{self.url}{t['id']}/", {"duration": "5 ngày 4 đêm"},
                          format="json", **self.admin)  # 28/12 -> 01/01: chạm lễ
        self.assertEqual(self.loai(t["id"])["2029-12-28"], "LE_TET")

    def test_dot_da_co_khach_giu_loai_ngay_cu(self):
        t = self.tao(["2029-12-28"], duration="2 ngày 1 đêm")
        LichKhoiHanh.objects.filter(tour_id=t["id"]).update(so_cho_da_dat=2)
        self.client.patch(f"{self.url}{t['id']}/", {"duration": "5 ngày 4 đêm"},
                          format="json", **self.admin)
        self.assertEqual(self.loai(t["id"])["2029-12-28"], "THUONG")

    def test_loai_ngay_cua(self):
        self.assertEqual(loai_ngay_cua(date(2030, 1, 1), date(2030, 1, 1)), "LE_TET")
        self.assertEqual(loai_ngay_cua(date(2030, 1, 2), date(2030, 1, 5)), "THUONG")
