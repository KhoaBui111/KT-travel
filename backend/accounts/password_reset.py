from html import escape
from urllib.parse import urlencode

from django.conf import settings
from django.core import signing
from django.core.mail import EmailMultiAlternatives

from .token import dau_van_tay_mat_khau

TOKEN_DAT_LAI_SALT = "kt-travel.password-reset"
TOKEN_DAT_LAI_HET_HAN = 30 * 60


def tao_token_dat_lai(tai_khoan):
    du_lieu = {
        "ma_tk": tai_khoan.ma_tk,
        "mat_khau_dau_van_tay": dau_van_tay_mat_khau(tai_khoan.mat_khau),
    }
    signer = signing.TimestampSigner(salt=TOKEN_DAT_LAI_SALT)
    return signer.sign_object(du_lieu)


def doc_token_dat_lai(token):
    signer = signing.TimestampSigner(salt=TOKEN_DAT_LAI_SALT)
    try:
        return signer.unsign_object(token, max_age=TOKEN_DAT_LAI_HET_HAN)
    except signing.BadSignature:
        return None


def tao_lien_ket_dat_lai(token):
    query = urlencode({"token": token})
    return f"{settings.FRONTEND_URL.rstrip('/')}/dat-lai-mat-khau?{query}"


def gui_email_dat_lai(tai_khoan, token):
    link = tao_lien_ket_dat_lai(token)
    ten = tai_khoan.ho_ten or "Quý khách"
    text = (
        f"Xin chào {ten},\n\n"
        f"Để đặt lại mật khẩu, mở liên kết này:\n{link}\n\n"
        "Link hết hạn sau 30 phút. Nếu bạn không yêu cầu, hãy bỏ qua thư này."
    )
    ten_html = escape(ten)
    link_html = escape(link, quote=True)
    html = (
        f"<p>Xin chào {ten_html},</p>"
        f'<p><a href="{link_html}">Đặt lại mật khẩu</a></p>'
        "<p>Link hết hạn sau 30 phút. Nếu bạn không yêu cầu, hãy bỏ qua thư này.</p>"
    )
    email = EmailMultiAlternatives(
        subject="[KT Travel] Đặt lại mật khẩu",
        body=text,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[tai_khoan.email],
    )
    email.attach_alternative(html, "text/html")
    email.send(fail_silently=False)
