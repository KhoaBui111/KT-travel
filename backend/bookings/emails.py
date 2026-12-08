"""Booking lifecycle email notifications."""

import logging
from threading import Thread

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from accounts.email_logging import log_email_failure

logger = logging.getLogger(__name__)


def dinh_dang_tien(so_tien):
    return f"{int(so_tien):,}".replace(",", ".") + " đ"


def _gui_email(thu, su_kien, don_id):
    try:
        thu.send(fail_silently=False)
    except Exception as error:
        log_email_failure(
            logger,
            "Booking email send failed",
            error,
            context=f": event={su_kien} order_id={don_id}",
        )


def _chuan_bi_email(don, su_kien, tieu_de, context=None):
    try:
        nguoi_nhan = (don.email_lien_he or "").strip() or don.tai_khoan.email
        if not nguoi_nhan:
            return
        du_lieu = {
            "don": don,
            "lien_ket": f"{settings.FRONTEND_URL.rstrip('/')}/transaction/{don.pk}",
            **(context or {}),
        }
        email = EmailMultiAlternatives(
            subject=tieu_de,
            body=render_to_string(f"emails/{su_kien}.txt", du_lieu),
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[nguoi_nhan],
        )
        email.attach_alternative(
            render_to_string(f"emails/{su_kien}.html", du_lieu), "text/html"
        )
        Thread(
            target=_gui_email,
            args=(email, su_kien, don.pk),
            daemon=True,
        ).start()
    except Exception:
        logger.exception("Booking email preparation failed: event=%s order_id=%s", su_kien, don.pk)


def gui_email_dat_tour(don):
    _chuan_bi_email(
        don,
        "dat_tour",
        "[KT Travel] Xác nhận đặt tour",
        {"tong_tien_hien_thi": dinh_dang_tien(don.tong_tien)},
    )


def gui_email_thanh_toan(don):
    _chuan_bi_email(
        don,
        "thanh_toan",
        "[KT Travel] Thanh toán thành công",
        {"so_tien_hien_thi": dinh_dang_tien(don.tong_tien)},
    )


def gui_email_huy_don(don, tu_dong=False):
    _chuan_bi_email(
        don,
        "huy_don",
        "[KT Travel] Xác nhận huỷ đơn",
        {
            "co_tien_hoan": don.so_tien_hoan and don.so_tien_hoan > 0,
            "so_tien_hoan_hien_thi": dinh_dang_tien(don.so_tien_hoan or 0),
            "ly_do_huy": don.ly_do_huy,
            "tu_dong_huy": tu_dong,
        },
    )


def gui_email_hoan_tien(hoan_tien):
    try:
        don = hoan_tien.don
        _chuan_bi_email(
            don,
            "hoan_tien",
            "[KT Travel] Đã hoàn tiền",
            {
                "hoan_tien": hoan_tien,
                "phuong_thuc_hien_thi": hoan_tien.get_phuong_thuc_display(),
                "so_tien_hien_thi": dinh_dang_tien(hoan_tien.so_tien),
            },
        )
    except Exception:
        logger.exception(
            "Booking email preparation failed: event=hoan_tien order_id=%s",
            hoan_tien.don_id,
        )
