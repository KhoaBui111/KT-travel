from unittest.mock import patch

from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from .models import TaiKhoan


class DangKyAPITest(APITestCase):
    url = "/api/auth/register/"

    def du_lieu(self, **kw):
        data = {
            "email": "khach@gmail.com",
            "mat_khau": "DuLich@2026",
            "ho_ten": "Nguyễn Văn A",
            "so_dien_thoai": "0912345678",
        }
        data.update(kw)
        return data

    def test_dang_ky_thanh_cong(self):
        res = self.client.post(self.url, self.du_lieu(), format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["email"], "khach@gmail.com")
        self.assertEqual(res.data["vai_tro"], "KHACH_HANG")
        self.assertNotIn("mat_khau", res.data)  # không lộ mật khẩu

    def test_mat_khau_duoc_bam(self):
        self.client.post(self.url, self.du_lieu(), format="json")
        tk = TaiKhoan.objects.get(email="khach@gmail.com")
        self.assertNotEqual(tk.mat_khau, "DuLich@2026")  # không lưu nguyên văn
        self.assertTrue(tk.kiem_tra_mat_khau("DuLich@2026"))

    def test_email_chuan_hoa_va_khong_trung(self):
        self.client.post(self.url, self.du_lieu(email="  Khach@Gmail.com "), format="json")
        res = self.client.post(self.url, self.du_lieu(email="KHACH@gmail.com"), format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res.data["email"][0], "Email này đã được đăng ký.")
        self.assertEqual(TaiKhoan.objects.count(), 1)

    def test_tu_choi_mat_khau_yeu(self):
        for mk in ["1234567", "88888888", "password"]:
            res = self.client.post(self.url, self.du_lieu(mat_khau=mk), format="json")
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST, mk)
            self.assertIn("mat_khau", res.data)

    def test_khong_tu_dat_vai_tro_quan_tri(self):
        res = self.client.post(self.url, self.du_lieu(vai_tro="QUAN_TRI"), format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(TaiKhoan.objects.get().vai_tro, "KHACH_HANG")

    def test_thieu_thong_tin_bat_buoc(self):
        res = self.client.post(self.url, {"email": "a@b.com"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        for f in ["mat_khau", "ho_ten"]:
            self.assertIn(f, res.data)

    def test_so_dien_thoai_sai(self):
        res = self.client.post(self.url, self.du_lieu(so_dien_thoai="09ab"), format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("so_dien_thoai", res.data)


class DangNhapAPITest(APITestCase):
    url = "/api/auth/login/"

    def setUp(self):
        self.tk = TaiKhoan(email="khach@gmail.com", ho_ten="Khách A")
        self.tk.set_mat_khau("DuLich@2026")
        self.tk.save()

    def dang_nhap(self, email="khach@gmail.com", mat_khau="DuLich@2026"):
        return self.client.post(self.url, {"email": email, "mat_khau": mat_khau}, format="json")

    def test_dang_nhap_dung_tra_token(self):
        res = self.dang_nhap(email="KHACH@gmail.com")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("token", res.data)
        self.assertEqual(res.data["tai_khoan"]["vai_tro"], "KHACH_HANG")
        self.assertNotIn("mat_khau", res.data["tai_khoan"])

    def test_sai_mat_khau_va_sai_email_cung_mot_thong_bao(self):
        r1 = self.dang_nhap(mat_khau="sai-roi-123")
        r2 = self.dang_nhap(email="khong@co.vn")
        self.assertEqual(r1.status_code, 400)
        self.assertEqual(r1.data, r2.data)

    def test_tai_khoan_bi_khoa(self):
        self.tk.trang_thai = TaiKhoan.TrangThai.BI_KHOA
        self.tk.save()
        self.assertEqual(self.dang_nhap().status_code, 400)

    def test_me_voi_token(self):
        token = self.dang_nhap().data["token"]
        res = self.client.get("/api/auth/me/", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["email"], "khach@gmail.com")

    def test_me_khong_token_hoac_token_gia(self):
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)
        res = self.client.get("/api/auth/me/", HTTP_AUTHORIZATION="Bearer abc.xyz")
        self.assertEqual(res.status_code, 401)


class DoiMatKhauAPITest(APITestCase):
    url = "/api/auth/change-password/"

    def setUp(self):
        self.tk = TaiKhoan(email="khach@gmail.com", ho_ten="Khách A")
        self.tk.set_mat_khau("DuLich@2026")
        self.tk.save()
        res = self.client.post(
            "/api/auth/login/",
            {"email": "khach@gmail.com", "mat_khau": "DuLich@2026"},
            format="json",
        )
        self.auth = {"HTTP_AUTHORIZATION": f"Bearer {res.data['token']}"}

    def doi(self, cu, moi, **kw):
        data = {"mat_khau_cu": cu, "mat_khau_moi": moi}
        return self.client.post(self.url, data, format="json", **kw)

    def test_doi_thanh_cong_va_dang_nhap_bang_mat_khau_moi(self):
        res = self.doi("DuLich@2026", "BienXanh#2027", **self.auth)
        self.assertEqual(res.status_code, 200)
        self.tk.refresh_from_db()
        self.assertTrue(self.tk.kiem_tra_mat_khau("BienXanh#2027"))
        self.assertFalse(self.tk.kiem_tra_mat_khau("DuLich@2026"))

    def test_sai_mat_khau_cu(self):
        res = self.doi("sai-mat-khau", "BienXanh#2027", **self.auth)
        self.assertEqual(res.status_code, 400)
        self.assertIn("mat_khau_cu", res.data)

    def test_mat_khau_moi_yeu_hoac_trung(self):
        self.assertEqual(self.doi("DuLich@2026", "12345678", **self.auth).status_code, 400)
        self.assertEqual(self.doi("DuLich@2026", "DuLich@2026", **self.auth).status_code, 400)

    def test_chua_dang_nhap(self):
        self.assertEqual(self.doi("DuLich@2026", "BienXanh#2027").status_code, 401)


class QuanLyTaiKhoanAPITest(APITestCase):
    """Admin: xem/tìm tài khoản, nâng/hạ quyền, khoá/mở khoá, cấp mật khẩu tạm."""

    url = "/api/auth/users/"

    def tao(self, email, vai_tro="KHACH_HANG"):
        from .token import tao_token

        tk = TaiKhoan(email=email, ho_ten="Test " + email.split("@")[0], vai_tro=vai_tro)
        tk.set_mat_khau("DuLich@2026")
        tk.save()
        return tk, {"HTTP_AUTHORIZATION": f"Bearer {tao_token(tk)}"}

    def setUp(self):
        self.admin, self.auth_admin = self.tao("admin@kt.vn", "QUAN_TRI")
        self.khach, self.auth_khach = self.tao("khach@kt.vn")

    def test_chi_admin_xem_duoc_va_tim_kiem(self):
        self.assertEqual(self.client.get(self.url, **self.auth_khach).status_code, 403)
        self.assertEqual(self.client.get(self.url).status_code, 401)
        r = self.client.get(self.url, **self.auth_admin)
        self.assertEqual([t["email"] for t in r.data], ["admin@kt.vn", "khach@kt.vn"])
        self.assertNotIn("mat_khau", r.data[0])  # không bao giờ trả mật khẩu (kể cả bản băm)
        r = self.client.get(self.url, {"q": "khach", "vai_tro": "KHACH_HANG"}, **self.auth_admin)
        self.assertEqual(len(r.data), 1)

    def test_khoa_tai_khoan_thi_token_cu_mat_hieu_luc(self):
        self.assertEqual(self.client.get("/api/auth/me/", **self.auth_khach).status_code, 200)
        r = self.client.patch(f"{self.url}{self.khach.pk}/", {"trang_thai": "BI_KHOA"},
                              format="json", **self.auth_admin)
        self.assertEqual(r.data["trang_thai"], "BI_KHOA")
        self.assertEqual(self.client.get("/api/auth/me/", **self.auth_khach).status_code, 401)
        dang_nhap = {"email": "khach@kt.vn", "mat_khau": "DuLich@2026"}
        r = self.client.post("/api/auth/login/", dang_nhap, format="json")
        self.assertEqual(r.status_code, 400)

    def test_khong_sua_email_va_khong_tu_khoa_minh(self):
        r = self.client.patch(f"{self.url}{self.khach.pk}/", {"email": "x@kt.vn"},
                              format="json", **self.auth_admin)
        self.assertEqual(r.data["email"], "khach@kt.vn")  # trường chỉ đọc bị bỏ qua
        r = self.client.patch(f"{self.url}{self.admin.pk}/", {"trang_thai": "BI_KHOA"},
                              format="json", **self.auth_admin)
        self.assertEqual(r.status_code, 400)

    def test_nang_ha_quyen(self):
        r = self.client.patch(f"{self.url}{self.khach.pk}/", {"vai_tro": "QUAN_TRI"},
                              format="json", **self.auth_admin)
        self.assertEqual(r.data["vai_tro"], "QUAN_TRI")
        self.assertEqual(self.client.get(self.url, **self.auth_khach).status_code, 200)
        r = self.client.patch(f"{self.url}{self.khach.pk}/", {"vai_tro": "KHACH_HANG"},
                              format="json", **self.auth_admin)
        self.assertEqual(self.client.get(self.url, **self.auth_khach).status_code, 403)
        r = self.client.patch(f"{self.url}{self.khach.pk}/", {"vai_tro": "SIEU_NHAN"},
                              format="json", **self.auth_admin)
        self.assertEqual(r.status_code, 400)

    def test_cap_mat_khau_tam(self):
        r = self.client.post(f"{self.url}{self.khach.pk}/reset-password/", **self.auth_admin)
        mk = r.data["mat_khau_tam"]
        self.assertEqual(len(mk), 12)
        self.khach.refresh_from_db()
        self.assertNotEqual(self.khach.mat_khau, mk)  # CSDL chỉ lưu bản băm
        r = self.client.post("/api/auth/login/", {"email": "khach@kt.vn", "mat_khau": mk},
                             format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.post(f"{self.url}{self.khach.pk}/reset-password/",
                                          **self.auth_khach).status_code, 403)


@override_settings(GOOGLE_CLIENT_ID="test-client-id.apps.googleusercontent.com")
class DangNhapGoogleAPITest(APITestCase):
    """Giả lập Google: thay xac_minh_google bằng hàm trả kết quả có sẵn."""

    url = "/api/auth/google/"

    def goi(self, info=None, loi=False):
        def gia(credential):
            if loi:
                raise ValueError("Token used too late")
            return info
        with patch("accounts.views.xac_minh_google", side_effect=gia):
            return self.client.post(self.url, {"credential": "jwt.gia.lap"}, format="json")

    def test_email_moi_tu_tao_tai_khoan_khach(self):
        r = self.goi({"email": "Moi.Nguoi@Gmail.com", "email_verified": True,
                      "name": "Người Mới"})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["tai_khoan"]["email"], "moi.nguoi@gmail.com")
        self.assertEqual(r.data["tai_khoan"]["vai_tro"], "KHACH_HANG")
        tk = TaiKhoan.objects.get(email="moi.nguoi@gmail.com")
        self.assertFalse(tk.kiem_tra_mat_khau(""))  # không có mật khẩu dùng được
        # token dùng được như đăng nhập thường
        me = self.client.get("/api/auth/me/", HTTP_AUTHORIZATION=f"Bearer {r.data['token']}")
        self.assertEqual(me.data["ho_ten"], "Người Mới")
        # đăng nhập Google lần 2 -> không tạo trùng
        self.goi({"email": "moi.nguoi@gmail.com", "email_verified": True, "name": "X"})
        self.assertEqual(TaiKhoan.objects.filter(email="moi.nguoi@gmail.com").count(), 1)

    def test_email_da_dang_ky_thi_vao_dung_tai_khoan_do(self):
        tk = TaiKhoan(email="admin@kt.vn", ho_ten="Admin", vai_tro="QUAN_TRI")
        tk.set_mat_khau("DuLich@2026")
        tk.save()
        r = self.goi({"email": "admin@kt.vn", "email_verified": True, "name": "Khác"})
        self.assertEqual((r.data["tai_khoan"]["ma_tk"], r.data["tai_khoan"]["vai_tro"]),
                         (tk.pk, "QUAN_TRI"))
        self.assertTrue(TaiKhoan.objects.get(pk=tk.pk).kiem_tra_mat_khau("DuLich@2026"))

    def test_tu_choi_token_sai_email_chua_xac_minh_va_tai_khoan_bi_khoa(self):
        self.assertEqual(self.goi(loi=True).status_code, 400)
        r = self.goi({"email": "a@gmail.com", "email_verified": False})
        self.assertEqual(r.status_code, 400)
        TaiKhoan.objects.create(email="khoa@gmail.com", ho_ten="K", mat_khau="!",
                                trang_thai="BI_KHOA")
        r = self.goi({"email": "khoa@gmail.com", "email_verified": True})
        self.assertIn("bị khóa", r.data["detail"])

    def test_khong_ket_noi_duoc_google(self):
        from google.auth.exceptions import TransportError

        with patch("accounts.views.xac_minh_google", side_effect=TransportError("mat mang")):
            r = self.client.post(self.url, {"credential": "x"}, format="json")
        self.assertEqual(r.status_code, 503)

    @override_settings(GOOGLE_CLIENT_ID="")
    def test_chua_cau_hinh(self):
        r = self.client.post(self.url, {"credential": "x"}, format="json")
        self.assertIn("chưa cấu hình", r.data["detail"])


class XoaTaiKhoanAPITest(APITestCase):
    """Xoá vĩnh viễn: chỉ admin, chỉ khách chưa có đơn, phải gõ lại email."""

    def tao(self, email, vai_tro="KHACH_HANG"):
        from .token import tao_token

        tk = TaiKhoan(email=email, ho_ten="T", vai_tro=vai_tro)
        tk.set_mat_khau("DuLich@2026")
        tk.save()
        return tk, {"HTTP_AUTHORIZATION": f"Bearer {tao_token(tk)}"}

    def setUp(self):
        self.admin, self.auth_admin = self.tao("admin@kt.vn", "QUAN_TRI")
        self.khach, self.auth_khach = self.tao("khach@kt.vn")

    def xoa(self, tk, xac_nhan, auth=None):
        return self.client.delete(f"/api/auth/users/{tk.pk}/", {"xac_nhan": xac_nhan},
                                  format="json", **(auth or self.auth_admin))

    def test_xoa_khach_chua_co_don(self):
        self.assertEqual(self.xoa(self.khach, "khach@kt.vn", self.auth_khach).status_code, 403)
        r = self.xoa(self.khach, "nham@kt.vn")
        self.assertIn("không khớp", r.data["detail"])
        r = self.xoa(self.khach, "  KHACH@kt.vn ")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertFalse(TaiKhoan.objects.filter(email="khach@kt.vn").exists())
        # token của tài khoản đã xoá không dùng được nữa
        self.assertEqual(self.client.get("/api/auth/me/", **self.auth_khach).status_code, 401)

    def test_khong_xoa_chinh_minh_va_admin_khac(self):
        self.assertIn("chính mình", self.xoa(self.admin, "admin@kt.vn").data["detail"])
        admin2, _ = self.tao("admin2@kt.vn", "QUAN_TRI")
        self.assertIn("hạ quyền", self.xoa(admin2, "admin2@kt.vn").data["detail"])

    def test_khong_xoa_khach_da_co_don(self):
        from datetime import date, timedelta

        from bookings.models import DonDatTour
        from tours.models import LichKhoiHanh, Tour

        tour = Tour.objects.create(ten_tour="T", gia_co_ban=1_000_000, so_ngay=2, so_dem=1,
                                   diem_khoi_hanh="A", diem_den="B")
        ngay = date.today() + timedelta(days=30)
        lkh = LichKhoiHanh.objects.create(tour=tour, ngay_khoi_hanh=ngay, ngay_ket_thuc=ngay,
                                          gia_nguoi_lon=1_000_000, tong_so_cho=5)
        DonDatTour.objects.create(tai_khoan=self.khach, lich_khoi_hanh=lkh, ho_ten_lien_he="K",
                                  sdt_lien_he="0900000000", email_lien_he="k@kt.vn",
                                  so_nguoi_lon=1, tong_tien=1_000_000, phuong_thuc_tt="VAN_PHONG",
                                  han_giu_cho=ngay)
        r = self.xoa(self.khach, "khach@kt.vn")
        self.assertEqual(r.status_code, 400)
        self.assertIn("1 đơn", r.data["detail"])
        self.assertTrue(TaiKhoan.objects.filter(pk=self.khach.pk).exists())
