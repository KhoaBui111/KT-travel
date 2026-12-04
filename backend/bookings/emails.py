"""Booking lifecycle email notifications."""

import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


def _gui_email(don, su_kien, tieu_de, context=None):
    try:
        nguoi_nhan = (don.email_lien_he or "").strip() or don.tai_khoan.email
        if not nguoi_nhan:
            return
        du_lieu = {
            "don": don,
            "lien_ket": f"{settings.FRONTEND_URL.rstrip('/')}/transaction/{don.pk}",
            **(context or {}),
        }
        thu = EmailMultiAlternatives(
            subject=tieu_de,
            body=render_to_string(f"emails/{su_kien}.txt", du_lieu),
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[nguoi_nhan],
        )
        thu.attach_alternative(
            render_to_string(f"emails/{su_kien}.html", du_lieu), "text/html"
        )
        thu.send(fail_silently=False)
    except Exception:
        logger.exception("Booking email failed: event=%s order_id=%s", su_kien, don.pk)


def gui_email_dat_tour(don):
    _gui_email(don, "dat_tour", "[KT Travel] Xác nhận đặt tour")


def gui_email_thanh_toan(don):
    _gui_email(
        don,
        "thanh_toan",
        "[KT Travel] Thanh toán thành công",
        {"so_tien": don.tong_tien},
    )


def gui_email_huy_don(don):
    _gui_email(
        don,
        "huy_don",
        "[KT Travel] Xác nhận huỷ đơn",
        {"co_tien_hoan": don.so_tien_hoan and don.so_tien_hoan > 0},
    )


def gui_email_hoan_tien(hoan_tien):
    don = hoan_tien.don
    _gui_email(
        don,
        "hoan_tien",
        "[KT Travel] Đã hoàn tiền",
        {
            "hoan_tien": hoan_tien,
            "phuong_thuc_hien_thi": hoan_tien.get_phuong_thuc_display(),
        },
    )
