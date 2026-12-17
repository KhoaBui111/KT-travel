from unittest.mock import patch

from django.contrib.auth.hashers import make_password
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from config.email_settings import build_email_settings

from .models import TaiKhoan, YeuCauMatKhau
from .token import tao_token


class EmailSettingsTests(SimpleTestCase):
    def test_brevo_takes_priority_and_uses_verified_sender(self):
        config = build_email_settings({
            "BREVO_API_KEY": "configured",
            "BREVO_SENDER_EMAIL": "verified@example.test",
            "EMAIL_HOST_USER": "fallback@example.test",
            "EMAIL_HOST_PASSWORD": "configured",
        })

        self.assertEqual(config["EMAIL_BACKEND"], "anymail.backends.brevo.EmailBackend")
        self.assertEqual(config["DEFAULT_FROM_EMAIL"], "KT Travel <verified@example.test>")
        self.assertEqual(config["ANYMAIL"]["BREVO_API_KEY"], "configured")
        self.assertEqual(config["ANYMAIL"]["REQUESTS_TIMEOUT"], 10)
        self.assertNotIn("EMAIL_HOST_USER", config)
        self.assertNotIn("EMAIL_HOST_PASSWORD", config)

    def test_default_from_email_overrides_provider_sender(self):
        config = build_email_settings({
            "BREVO_API_KEY": "configured",
            "BREVO_SENDER_EMAIL": "verified@example.test",
            "DEFAULT_FROM_EMAIL": "Travel <override@example.test>",
        })

        self.assertEqual(config["DEFAULT_FROM_EMAIL"], "Travel <override@example.test>")

    def test_brevo_requires_a_configured_sender(self):
        with self.assertRaises(ValueError):
            build_email_settings({"BREVO_API_KEY": "configured"})

    def test_gmail_smtp_is_used_when_brevo_is_not_configured(self):
        config = build_email_settings({
            "EMAIL_HOST_USER": "gmail@example.test",
            "EMAIL_HOST_PASSWORD": "configured",
        })

        self.assertEqual(config["EMAIL_BACKEND"], "django.core.mail.backends.smtp.EmailBackend")
        self.assertEqual(config["EMAIL_HOST"], "smtp.gmail.com")
        self.assertEqual(config["EMAIL_PORT"], 587)
        self.assertTrue(config["EMAIL_USE_TLS"])
        self.assertEqual(config["EMAIL_HOST_USER"], "gmail@example.test")
        self.assertEqual(config["EMAIL_HOST_PASSWORD"], "configured")
        self.assertEqual(config["DEFAULT_FROM_EMAIL"], "KT Travel <gmail@example.test>")
        self.assertNotIn("ANYMAIL", config)

    def test_console_backend_is_used_without_provider_credentials(self):
        config = build_email_settings({})

        self.assertEqual(
            config["EMAIL_BACKEND"],
            "django.core.mail.backends.console.EmailBackend",
        )
        self.assertNotIn("EMAIL_HOST_USER", config)
        self.assertNotIn("EMAIL_HOST_PASSWORD", config)
        self.assertEqual(config["DEFAULT_FROM_EMAIL"], "KT Travel <noreply@localhost>")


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

    def test_doi_xong_van_dung_tiep_bang_token_moi_token_cu_het_han(self):
        res = self.doi("DuLich@2026", "BienXanh#2027", **self.auth)
        self.assertEqual(res.status_code, 200)
        cu = self.client.get("/api/auth/me/", **self.auth)
        moi = self.client.get(
            "/api/auth/me/", HTTP_AUTHORIZATION=f"Bearer {res.data['token']}"
        )
        self.assertEqual(cu.status_code, 401)
        self.assertEqual(moi.status_code, 200)

    def test_sai_mat_khau_cu(self):
        res = self.doi("sai-mat-khau", "BienXanh#2027", **self.auth)
        self.assertEqual(res.status_code, 400)
        self.assertIn("mat_khau_cu", res.data)

    def test_mat_khau_moi_yeu_hoac_trung(self):
        self.assertEqual(self.doi("DuLich@2026", "12345678", **self.auth).status_code, 400)
        self.assertEqual(self.doi("DuLich@2026", "DuLich@2026", **self.auth).status_code, 400)

    def test_chua_dang_nhap(self):
        self.assertEqual(self.doi("DuLich@2026", "BienXanh#2027").status_code, 401)


class PasswordResetAPITest(APITestCase):
    request_url = "/api/auth/password-reset/"
    response_body = {
        "detail": (
            "Đã gửi yêu cầu. Nếu email có tài khoản, link đặt lại mật khẩu đã được gửi vào email "
            "(hiệu lực 30 phút). Nếu không nhận được, quản trị viên sẽ liên hệ qua số điện thoại."
        )
    }

    def setUp(self):
        cache.clear()
        self.account = TaiKhoan(
            email="customer@example.com", ho_ten="Nguyễn Văn An", so_dien_thoai="0901234567"
        )
        self.account.set_mat_khau("OldPass#2026")
        self.account.save()
        self.admin = TaiKhoan(
            email="admin@example.com", ho_ten="Admin", vai_tro="QUAN_TRI"
        )
        self.admin.set_mat_khau("AdminPass#2026")
        self.admin.save()
        self.auth_admin = {"HTTP_AUTHORIZATION": f"Bearer {tao_token(self.admin)}"}

    def send_request(self, email, name="Nguyen Van An", phone="090 123 4567", reason="Help"):
        return self.client.post(
            self.request_url,
            {"email": email, "ho_ten": name, "so_dien_thoai": phone, "ly_do": reason},
            format="json",
        )

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_django_gui_link_qua_email_va_link_dung_1_lan(self):
        import re

        from django.core import mail

        res = self.send_request(self.account.email)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        thu = mail.outbox[0]
        self.assertEqual(thu.to, [self.account.email])
        self.assertIn("Đặt lại mật khẩu", thu.subject)
        token = re.search(r"token=([^\s&\"]+)", thu.body).group(1)
        from urllib.parse import unquote
        token = unquote(token)

        url = "/api/auth/password-reset/confirm/"
        yeu = self.client.post(url, {"token": token, "mat_khau_moi": "123"}, format="json")
        self.assertEqual(yeu.status_code, 400)  # mật khẩu yếu bị chặn
        ok = self.client.post(url, {"token": token, "mat_khau_moi": "BienXanh#2027"}, format="json")
        self.assertEqual(ok.status_code, 200, ok.data)
        self.account.refresh_from_db()
        self.assertTrue(self.account.kiem_tra_mat_khau("BienXanh#2027"))
        self.assertFalse(self.account.dung_mk_tam)
        self.assertEqual(
            YeuCauMatKhau.objects.get(tai_khoan=self.account).trang_thai,
            YeuCauMatKhau.TrangThai.DA_XU_LY,
        )
        moi = {"token": token, "mat_khau_moi": "KhacNua#2028"}
        lan2 = self.client.post(url, moi, format="json")
        self.assertEqual(lan2.status_code, 400)  # link chỉ dùng 1 lần
        sai = self.client.post(url, {"token": "abc", "mat_khau_moi": "KhacNua#2028"}, format="json")
        self.assertEqual(sai.status_code, 400)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_email_khong_co_tai_khoan_hoac_bi_khoa_thi_khong_gui(self):
        from django.core import mail

        self.send_request("khongco@example.com")
        self.account.trang_thai = TaiKhoan.TrangThai.BI_KHOA
        self.account.save(update_fields=["trang_thai"])
        self.send_request(self.account.email)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend")
    def test_gui_email_loi_van_tra_200_va_giu_yeu_cau_cho_admin(self):
        loi = OSError("Network is unreachable")
        with patch("accounts.views.gui_email_dat_lai", side_effect=loi):
            res = self.send_request(self.account.email)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(
            YeuCauMatKhau.objects.filter(
                tai_khoan=self.account, trang_thai=YeuCauMatKhau.TrangThai.CHO_XU_LY
            ).exists()
        )

    @override_settings(
        EMAIL_BACKEND="anymail.backends.brevo.EmailBackend",
        ANYMAIL={"BREVO_API_KEY": "xkeysib-bi-mat"},
    )
    def test_loi_brevo_ghi_status_code_va_che_key(self):
        from anymail.exceptions import AnymailRequestsAPIError

        class _PhanHoi:
            status_code = 401
            text = '{"code":"unauthorized","message":"Key not found xkeysib-bi-mat"}'

        loi = AnymailRequestsAPIError(
            "Brevo API response 401", status_code=401, response=_PhanHoi()
        )
        with patch("accounts.views.gui_email_dat_lai", side_effect=loi):
            with self.assertLogs("accounts.views", level="ERROR") as logs:
                res = self.send_request(self.account.email)
        self.assertEqual(res.status_code, 200)
        dong_log = "\n".join(logs.output)
        self.assertIn("status_code=401", dong_log)
        self.assertIn("unauthorized", dong_log)
        self.assertNotIn("xkeysib-bi-mat", dong_log)

    def test_known_and_unknown_email_have_same_response_and_pending_request_dedupes(self):
        known = self.send_request(self.account.email)
        unknown = self.send_request("missing@example.com")
        updated = self.send_request(
            self.account.email.upper(), reason="Updated reason"
        )

        self.assertEqual(known.status_code, 200)
        self.assertEqual(known.data, self.response_body)
        self.assertEqual(unknown.data, known.data)
        self.assertEqual(updated.data, known.data)
        self.assertEqual(YeuCauMatKhau.objects.count(), 2)
        request_row = YeuCauMatKhau.objects.get(email=self.account.email)
        self.assertEqual(request_row.ly_do, "Updated reason")
        self.assertEqual(request_row.tai_khoan, self.account)
        self.assertIsNone(YeuCauMatKhau.objects.get(email="missing@example.com").tai_khoan)

    def test_admin_request_list_reports_diacritic_and_phone_matches(self):
        self.send_request(self.account.email)

        response = self.client.get(
            "/api/auth/password-requests/?trang_thai=CHO_XU_LY", **self.auth_admin
        )

        self.assertEqual(response.status_code, 200)
        row = response.data[0]
        self.assertTrue(row["co_tai_khoan"])
        self.assertTrue(row["khop_ho_ten"])
        self.assertTrue(row["khop_sdt"])
        self.assertEqual(row["ma_tk"], self.account.pk)
        self.assertEqual(row["trang_thai_tai_khoan"], "HOAT_DONG")
        customer_auth = {"HTTP_AUTHORIZATION": f"Bearer {tao_token(self.account)}"}
        self.assertEqual(
            self.client.get("/api/auth/password-requests/", **customer_auth).status_code,
            403,
        )
        self.assertEqual(
            self.client.get("/api/auth/password-requests/").status_code, 401
        )

    def test_admin_can_reject_request_and_non_admin_cannot(self):
        self.send_request(self.account.email)
        request_row = YeuCauMatKhau.objects.get(email=self.account.email)
        customer_auth = {"HTTP_AUTHORIZATION": f"Bearer {tao_token(self.account)}"}
        url = f"/api/auth/password-requests/{request_row.pk}/reject/"

        self.assertEqual(self.client.post(url, {}, format="json", **customer_auth).status_code, 403)
        response = self.client.post(
            url, {"ghi_chu_admin": "Could not verify"}, format="json", **self.auth_admin
        )

        self.assertEqual(response.status_code, 200)
        request_row.refresh_from_db()
        self.assertEqual(request_row.trang_thai, YeuCauMatKhau.TrangThai.TU_CHOI)
        self.assertEqual(request_row.nguoi_xu_ly, self.admin)
        self.assertTrue(request_row.ngay_xu_ly)

    def test_admin_issued_weak_password_works_and_change_clears_temporary_flag(self):
        self.send_request(self.account.email)

        issued = self.client.post(
            f"/api/auth/users/{self.account.pk}/reset-password/",
            {"mat_khau_moi": "1234"}, format="json", **self.auth_admin,
        )
        self.assertEqual(issued.status_code, 200, issued.data)
        self.assertEqual(issued.data["mat_khau_tam"], "1234")
        self.account.refresh_from_db()
        self.assertTrue(self.account.dung_mk_tam)
        request_row = YeuCauMatKhau.objects.get(email=self.account.email)
        self.assertEqual(request_row.trang_thai, YeuCauMatKhau.TrangThai.DA_XU_LY)
        self.assertEqual(request_row.nguoi_xu_ly, self.admin)

        login = self.client.post(
            "/api/auth/login/",
            {"email": self.account.email, "mat_khau": "1234"}, format="json",
        )
        self.assertEqual(login.status_code, 200)
        self.assertTrue(login.data["tai_khoan"]["dung_mk_tam"])
        auth = {"HTTP_AUTHORIZATION": f"Bearer {login.data['token']}"}
        changed = self.client.post(
            "/api/auth/change-password/",
            {"mat_khau_cu": "1234", "mat_khau_moi": "NewTravel#2026"},
            format="json", **auth,
        )
        self.assertEqual(changed.status_code, 200)
        login_again = self.client.post(
            "/api/auth/login/",
            {"email": self.account.email, "mat_khau": "NewTravel#2026"}, format="json",
        )
        self.assertFalse(login_again.data["tai_khoan"]["dung_mk_tam"])
        me = self.client.get(
            "/api/auth/me/",
            HTTP_AUTHORIZATION=f"Bearer {login_again.data['token']}",
        )
        self.assertFalse(me.data["dung_mk_tam"])

    def test_password_reset_throttle_is_preserved(self):
        for index in range(3):
            response = self.send_request(f"customer{index}@example.com")
            self.assertEqual(response.status_code, 200)

        limited = self.send_request("customer4@example.com")

        self.assertEqual(limited.status_code, 429)
        self.assertIn("quá nhiều yêu cầu", str(limited.data["detail"]))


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
        self.assertTrue(self.khach.dung_mk_tam)
        self.assertNotEqual(self.khach.mat_khau, mk)  # CSDL chỉ lưu bản băm
        r = self.client.post("/api/auth/login/", {"email": "khach@kt.vn", "mat_khau": mk},
                             format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.post(f"{self.url}{self.khach.pk}/reset-password/",
                                          **self.auth_khach).status_code, 401)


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


class AdminKhongDuocXoaTaiKhoanAPITest(APITestCase):
    """Admin chỉ giám sát + khoá / mở khoá, KHÔNG xoá được tài khoản nào."""

    def tao(self, email, vai_tro="KHACH_HANG"):
        from .token import tao_token

        tk = TaiKhoan(email=email, ho_ten="T", vai_tro=vai_tro)
        tk.set_mat_khau("DuLich@2026")
        tk.save()
        return tk, {"HTTP_AUTHORIZATION": f"Bearer {tao_token(tk)}"}

    def setUp(self):
        self.admin, self.auth_admin = self.tao("admin@kt.vn", "QUAN_TRI")
        self.khach, _ = self.tao("khach@kt.vn")
        self.url = f"/api/auth/users/{self.khach.pk}/"

    def test_admin_goi_delete_bi_chan(self):
        r = self.client.delete(self.url, {"xac_nhan": "khach@kt.vn"},
                               format="json", **self.auth_admin)
        self.assertEqual(r.status_code, 405)
        self.assertTrue(TaiKhoan.objects.filter(pk=self.khach.pk).exists())

    def test_admin_van_khoa_va_mo_khoa_duoc(self):
        for trang_thai in ("BI_KHOA", "HOAT_DONG"):
            r = self.client.patch(self.url, {"trang_thai": trang_thai},
                                  format="json", **self.auth_admin)
            self.assertEqual(r.status_code, 200, r.data)
            self.khach.refresh_from_db()
            self.assertEqual(self.khach.trang_thai, trang_thai)


class KhachHuyTaiKhoanAPITest(APITestCase):
    """Khách tự huỷ tài khoản: xác nhận mật khẩu, chặn khi còn đơn mở, ẩn danh khi có đơn cũ."""

    url = "/api/auth/me/"

    def setUp(self):
        from datetime import date, timedelta

        from tours.models import LichKhoiHanh, Tour

        from .token import tao_token

        self.tk = TaiKhoan(email="khach@kt.vn", ho_ten="Nguyễn Văn A", so_dien_thoai="0912345678")
        self.tk.set_mat_khau("DuLich@2026")
        self.tk.save()
        self.auth = {"HTTP_AUTHORIZATION": f"Bearer {tao_token(self.tk)}"}
        admin = TaiKhoan(email="admin@kt.vn", ho_ten="Ad", vai_tro="QUAN_TRI")
        admin.set_mat_khau("DuLich@2026")
        admin.save()
        self.auth_admin = {"HTTP_AUTHORIZATION": f"Bearer {tao_token(admin)}"}
        tour = Tour.objects.create(ten_tour="T", gia_co_ban=1_000_000, so_ngay=2, so_dem=1,
                                   diem_khoi_hanh="A", diem_den="B")
        ngay = date.today() + timedelta(days=30)
        self.lkh = LichKhoiHanh.objects.create(tour=tour, ngay_khoi_hanh=ngay, ngay_ket_thuc=ngay,
                                               gia_nguoi_lon=1_000_000, tong_so_cho=5)

    def tao_don(self, trang_thai):
        from bookings.models import DonDatTour

        return DonDatTour.objects.create(
            tai_khoan=self.tk, lich_khoi_hanh=self.lkh, ho_ten_lien_he="A",
            sdt_lien_he="0900000000", email_lien_he="a@kt.vn", so_nguoi_lon=1,
            tong_tien=1_000_000, phuong_thuc_tt="VAN_PHONG", han_giu_cho=self.lkh.ngay_khoi_hanh,
            trang_thai=trang_thai)

    def huy(self, xac_nhan):
        return self.client.delete(self.url, {"xac_nhan": xac_nhan}, format="json", **self.auth)

    def emails_admin_thay(self):
        return [t["email"] for t in self.client.get("/api/auth/users/", **self.auth_admin).data]

    def test_sai_mat_khau(self):
        self.assertEqual(self.huy("sai").data["detail"], "Mật khẩu không đúng.")

    def test_chua_co_don_thi_xoa_han(self):
        r = self.huy("DuLich@2026")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertFalse(TaiKhoan.objects.filter(pk=self.tk.pk).exists())
        self.assertNotIn("khach@kt.vn", self.emails_admin_thay())

    def test_con_don_dang_mo_thi_chan(self):
        self.tao_don("CHO_THANH_TOAN")
        r = self.huy("DuLich@2026")
        self.assertEqual(r.status_code, 400)
        self.assertIn("1 đơn", r.data["detail"])

    def test_chi_co_don_cu_thi_an_danh(self):
        don = self.tao_don("HOAN_THANH")
        r = self.huy("DuLich@2026")
        self.assertEqual(r.status_code, 200, r.data)
        self.tk.refresh_from_db()
        self.assertEqual(self.tk.email, f"xoa-{self.tk.pk}@kttravel.invalid")
        self.assertEqual((self.tk.ho_ten, self.tk.so_dien_thoai, self.tk.trang_thai),
                         ("Tài khoản đã huỷ", None, "BI_KHOA"))
        don.refresh_from_db()  # đơn cũ vẫn còn, vẫn trỏ đúng tài khoản
        self.assertEqual(don.tai_khoan_id, self.tk.pk)
        self.assertNotIn(self.tk.email, self.emails_admin_thay())  # biến mất bên admin
        self.assertEqual(self.client.get(self.url, **self.auth).status_code, 401)  # bị đăng xuất
        # email cũ được giải phóng: đăng ký lại được
        r = self.client.post("/api/auth/register/", {"email": "khach@kt.vn",
                             "mat_khau": "DuLich@2026", "ho_ten": "Mới"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)

    def test_tai_khoan_google_xac_nhan_bang_email(self):
        self.tk.mat_khau = make_password(None)
        self.tk.save()
        self.auth = {"HTTP_AUTHORIZATION": f"Bearer {tao_token(self.tk)}"}
        self.assertEqual(self.huy("DuLich@2026").status_code, 400)
        self.assertEqual(self.huy(" KHACH@kt.vn ").status_code, 200)

    def test_admin_khong_tu_huy_va_chan_dang_ky_email_dac_biet(self):
        r = self.client.delete(self.url, {"xac_nhan": "DuLich@2026"}, format="json",
                               **self.auth_admin)
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/auth/register/", {"email": "an@kttravel.invalid",
                             "mat_khau": "DuLich@2026", "ho_ten": "X"}, format="json")
        self.assertEqual(r.status_code, 400)
