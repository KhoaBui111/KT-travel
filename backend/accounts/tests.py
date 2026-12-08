from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, unquote, urlparse

from anymail.exceptions import AnymailError
from django.contrib.auth.hashers import make_password
from django.core import mail, signing
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from config.email_settings import build_email_settings

from .models import TaiKhoan
from .password_reset import TOKEN_DAT_LAI_SALT, tao_token_dat_lai
from .token import dau_van_tay_mat_khau, tao_token


class TestAnymailError(AnymailError):
    def __init__(self, status_code, response):
        super().__init__("provider rejected email")
        self.status_code = status_code
        self.response = response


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

    def test_sai_mat_khau_cu(self):
        res = self.doi("sai-mat-khau", "BienXanh#2027", **self.auth)
        self.assertEqual(res.status_code, 400)
        self.assertIn("mat_khau_cu", res.data)

    def test_mat_khau_moi_yeu_hoac_trung(self):
        self.assertEqual(self.doi("DuLich@2026", "12345678", **self.auth).status_code, 400)
        self.assertEqual(self.doi("DuLich@2026", "DuLich@2026", **self.auth).status_code, 400)

    def test_chua_dang_nhap(self):
        self.assertEqual(self.doi("DuLich@2026", "BienXanh#2027").status_code, 401)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class PasswordResetAPITest(APITestCase):
    request_url = "/api/auth/password-reset/"
    confirm_url = "/api/auth/password-reset/confirm/"
    thong_bao = "Nếu email có trong hệ thống, bạn sẽ nhận được thư hướng dẫn trong vài phút."
    loi_link = "Link đặt lại mật khẩu không hợp lệ hoặc đã hết hạn."

    def setUp(self):
        cache.clear()
        self.tk = TaiKhoan(email="khach@gmail.com", ho_ten="Khách A")
        self.tk.set_mat_khau("DuLich@2026")
        self.tk.save()

    def yeu_cau(self, email):
        return self.client.post(self.request_url, {"email": email}, format="json")

    def token_trong_thu(self):
        link = next(
            line for line in mail.outbox[0].body.splitlines()
            if "/dat-lai-mat-khau?" in line
        )
        return parse_qs(urlparse(link).query)["token"][0]

    def xac_nhan(self, token, mat_khau="BienXanh#2027"):
        return self.client.post(
            self.confirm_url,
            {"token": token, "mat_khau_moi": mat_khau},
            format="json",
        )

    def test_gui_thu_co_link_va_email_khong_ton_tai_nhan_cung_thong_bao(self):
        da_dang_ky = self.yeu_cau("  KHACH@GMAIL.COM ")
        khong_dang_ky = self.yeu_cau("khong-co@gmail.com")

        self.assertEqual(da_dang_ky.status_code, status.HTTP_200_OK)
        self.assertEqual(khong_dang_ky.status_code, status.HTTP_200_OK)
        self.assertEqual(da_dang_ky.data, {"detail": self.thong_bao})
        self.assertEqual(khong_dang_ky.data, da_dang_ky.data)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "[KT Travel] Đặt lại mật khẩu")
        self.assertEqual(mail.outbox[0].to, [self.tk.email])
        token = self.token_trong_thu()
        self.assertIn("https://kt-travel.vercel.app/dat-lai-mat-khau?", mail.outbox[0].body)
        self.assertIn(token, unquote(mail.outbox[0].alternatives[0][0]))
        self.assertIn("hết hạn sau 30 phút", mail.outbox[0].body)

    def test_tai_khoan_bi_khoa_khong_nhan_thu_va_thong_bao_khong_doi(self):
        self.tk.trang_thai = TaiKhoan.TrangThai.BI_KHOA
        self.tk.save(update_fields=["trang_thai"])

        response = self.yeu_cau(self.tk.email)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"detail": self.thong_bao})
        self.assertEqual(mail.outbox, [])

    @patch("accounts.views.gui_email_dat_lai", side_effect=RuntimeError("transport failed"))
    def test_non_provider_email_failure_uses_exception_log(self, send_email):
        with self.assertLogs("accounts.views", level="ERROR") as logs:
            response = self.yeu_cau(self.tk.email)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("RuntimeError", logs.output[0])
        self.assertIn("transport failed", logs.output[0])
        send_email.assert_called_once()

    @override_settings(ANYMAIL={"BREVO_API_KEY": "test-api-key"})
    @patch("accounts.views.tao_token_dat_lai", return_value="reset-secret-token")
    @patch("accounts.views.gui_email_dat_lai")
    def test_provider_failure_logs_status_without_secrets(self, send_email, create_token):
        token = "reset-secret-token"
        response_body = (
            "Denied key=test-api-key token=reset-secret-token "
            "url=https://example.test/reset/reset-secret-token"
        )
        send_email.side_effect = TestAnymailError(
            401,
            SimpleNamespace(text=response_body),
        )

        with self.assertLogs("accounts.views", level="ERROR") as logs:
            response = self.yeu_cau(self.tk.email)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("status_code=401", logs.output[0])
        self.assertNotIn("test-api-key", logs.output[0])
        self.assertNotIn(token, logs.output[0])
        self.assertNotIn("https://", logs.output[0])
        send_email.assert_called_once()
        create_token.assert_called_once_with(self.tk)

    def test_token_doi_mat_khau_mot_lan_va_vo_hieu_hoa_token_dang_nhap_cu(self):
        self.yeu_cau(self.tk.email)
        reset_token = self.token_trong_thu()
        old_auth = {"HTTP_AUTHORIZATION": f"Bearer {tao_token(self.tk)}"}

        response = self.xac_nhan(reset_token)

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.tk.refresh_from_db()
        self.assertTrue(self.tk.kiem_tra_mat_khau("BienXanh#2027"))
        self.assertEqual(self.client.get("/api/auth/me/", **old_auth).status_code, 401)
        login = self.client.post(
            "/api/auth/login/",
            {"email": self.tk.email, "mat_khau": "BienXanh#2027"},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertEqual(self.xac_nhan(reset_token).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.xac_nhan(reset_token).data, {"detail": self.loi_link})

    def test_token_bi_sua_hoac_het_han_tra_cung_loi(self):
        reset_token = tao_token_dat_lai(self.tk)
        token_sai = ("A" if reset_token[0] != "A" else "B") + reset_token[1:]
        bi_sua = self.xac_nhan(token_sai)
        self.assertEqual(bi_sua.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(bi_sua.data, {"detail": self.loi_link})

        signer = signing.TimestampSigner(salt=TOKEN_DAT_LAI_SALT)
        payload = {
            "ma_tk": self.tk.pk,
            "mat_khau_dau_van_tay": self.tk.mat_khau[-10:],
        }
        with patch("django.core.signing.time.time", return_value=1_800_000_000):
            het_han_token = signer.sign_object(payload)
        with patch("django.core.signing.time.time", return_value=1_800_001_801):
            het_han = self.xac_nhan(het_han_token)

        self.assertEqual(het_han.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(het_han.data, {"detail": self.loi_link})

    def test_mat_khau_yeu_bi_tu_choi(self):
        self.yeu_cau(self.tk.email)

        response = self.xac_nhan(self.token_trong_thu(), "12345678")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("mat_khau_moi", response.data)

    def test_gioi_han_3_yeu_cau_moi_10_phut_moi_ip(self):
        for i in range(3):
            self.assertEqual(self.yeu_cau(f"khach{i}@example.com").status_code, 200)

        bi_gioi_han = self.yeu_cau("khach-cuoi@example.com")

        self.assertEqual(bi_gioi_han.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_google_account_fingerprint_stays_stable_without_password(self):
        self.tk.mat_khau = make_password(None)
        self.tk.save(update_fields=["mat_khau"])
        auth = {"HTTP_AUTHORIZATION": f"Bearer {tao_token(self.tk)}"}

        self.tk.mat_khau = make_password(None)
        self.tk.save(update_fields=["mat_khau"])

        self.assertEqual(dau_van_tay_mat_khau(None), "no-password")
        self.assertEqual(self.client.get("/api/auth/me/", **auth).status_code, 200)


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
