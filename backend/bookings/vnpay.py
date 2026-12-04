"""VNPay sandbox (phiên bản API 2.1.0).

Luồng:
  1. tao_url_thanh_toan(): tạo dòng thanh_toan (DANG_XU_LY) + URL có chữ ký
     -> trình duyệt chuyển sang trang VNPay
  2. Khách trả tiền trên trang VNPay (thẻ test của sandbox)
  3. VNPay gửi kết quả về theo 2 đường, CẢ HAI cùng gọi xu_ly_ket_qua():
     - IPN  : máy chủ VNPay gọi thẳng backend (đáng tin nhất, không phụ thuộc trình duyệt)
     - Return: trình duyệt khách quay về trang React -> React gửi lại tham số cho backend
  xu_ly_ket_qua() chạy được nhiều lần mà kết quả không đổi (idempotent).

Chữ ký: HMAC-SHA512( sắp xếp tham số theo tên, nối "ten=gia_tri&..." đã URL-encode, khoá bí mật ).
"""

import hashlib
import hmac
import logging
from datetime import timedelta
from urllib.parse import quote_plus
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from . import emails
from .models import DonDatTour, HoanTien, MaGiamGia, ThanhToan

GIO_VN = ZoneInfo("Asia/Ho_Chi_Minh")  # VNPay yêu cầu thời gian theo GMT+7
HET_HAN_TOI_DA = timedelta(minutes=15)  # trang thanh toán VNPay mở tối đa 15 phút
logger = logging.getLogger(__name__)


def da_cau_hinh():
    return bool(settings.VNPAY_TMN_CODE and settings.VNPAY_HASH_SECRET)


def _chuoi_ky(params):
    """Sắp xếp theo tên tham số rồi nối thành chuỗi query (đúng cách VNPay ký)."""
    return "&".join(
        f"{k}={quote_plus(str(v))}" for k, v in sorted(params.items()) if v not in ("", None)
    )


def ky(params):
    return hmac.new(
        settings.VNPAY_HASH_SECRET.encode(), _chuoi_ky(params).encode(), hashlib.sha512
    ).hexdigest()


def kiem_tra_chu_ky(params):
    """True nếu tham số VNPay gửi về đúng là do VNPay ký (không bị sửa số tiền, mã đơn...)."""
    chu_ky = params.get("vnp_SecureHash", "")
    du_lieu = {
        k: v for k, v in params.items()
        if k.startswith("vnp_") and k not in ("vnp_SecureHash", "vnp_SecureHashType")
    }
    return bool(chu_ky) and hmac.compare_digest(ky(du_lieu).lower(), chu_ky.lower())


def _gio_vn(dt):
    return dt.astimezone(GIO_VN).strftime("%Y%m%d%H%M%S")


@transaction.atomic
def tao_url_thanh_toan(don, ip, return_url):
    if not da_cau_hinh():
        raise ValidationError(
            {"detail": "Máy chủ chưa cấu hình VNPay (VNPAY_TMN_CODE / VNPAY_HASH_SECRET)."}
        )
    don = DonDatTour.objects.select_for_update().get(pk=don.pk)
    bay_gio = timezone.now()
    if don.trang_thai != DonDatTour.TrangThai.CHO_THANH_TOAN:
        raise ValidationError({"detail": (
            f"Đơn đang ở trạng thái '{don.get_trang_thai_display()}', không thể thanh toán."
        )})
    if don.phuong_thuc_tt != DonDatTour.PhuongThuc.VNPAY:
        raise ValidationError({"detail": "Đơn này không chọn phương thức VNPay."})
    if don.han_giu_cho <= bay_gio:
        raise ValidationError({"detail": "Đơn đã quá hạn giữ chỗ."})

    tt = ThanhToan.objects.create(
        don=don, so_tien=don.tong_tien, phuong_thuc=DonDatTour.PhuongThuc.VNPAY, thoi_gian=bay_gio
    )
    # Mã giao dịch duy nhất cho mỗi lần thử: <mã đơn>-<mã thanh toán>
    tt.ma_giao_dich = f"{don.ma_don}-{tt.ma_tt}"
    tt.save(update_fields=["ma_giao_dich"])

    # không cho trả tiền sau khi đã hết hạn giữ chỗ
    het_han = min(bay_gio + HET_HAN_TOI_DA, don.han_giu_cho)
    params = {
        "vnp_Version": "2.1.0",
        "vnp_Command": "pay",
        "vnp_TmnCode": settings.VNPAY_TMN_CODE,
        "vnp_Amount": int(don.tong_tien) * 100,  # VNPay tính theo đơn vị 1/100 đồng
        "vnp_CurrCode": "VND",
        "vnp_TxnRef": tt.ma_giao_dich,
        "vnp_OrderInfo": f"Thanh toan don dat tour {don.ma_don}",  # không dấu
        "vnp_OrderType": "other",
        "vnp_Locale": "vn",
        "vnp_ReturnUrl": return_url,
        "vnp_IpAddr": ip or "127.0.0.1",
        "vnp_CreateDate": _gio_vn(bay_gio),
        "vnp_ExpireDate": _gio_vn(het_han),
    }
    url = f"{settings.VNPAY_PAYMENT_URL}?{_chuoi_ky(params)}&vnp_SecureHash={ky(params)}"
    return tt, url


def xu_ly_ket_qua(params):
    """Xử lý kết quả VNPay gửi về. Trả (RspCode, thông điệp, thanh_toan | None).

    RspCode theo tài liệu IPN của VNPay:
      00 xác nhận thành công · 01 không tìm thấy giao dịch · 02 đã xử lý trước đó
      04 sai số tiền · 97 sai chữ ký · 99 lỗi khác
    """
    if not kiem_tra_chu_ky(params):
        return "97", "Invalid signature", None
    with transaction.atomic():
        tt = (
            ThanhToan.objects.select_for_update()
            .select_related("don")
            .filter(ma_giao_dich=params.get("vnp_TxnRef", ""))
            .first()
        )
        if tt is None:
            return "01", "Order not found", None
        try:
            so_tien = int(params.get("vnp_Amount", "0")) // 100
        except ValueError:
            so_tien = -1
        if so_tien != int(tt.so_tien):
            return "04", "Invalid amount", tt
        if tt.trang_thai != ThanhToan.TrangThai.DANG_XU_LY:
            return "02", "Order already confirmed", tt  # VNPay gọi lại lần 2: không làm gì thêm

        ma = params.get("vnp_ResponseCode", "")
        tt.ma_phan_hoi = ma
        thanh_cong = ma == "00" and params.get("vnp_TransactionStatus", "00") == "00"
        tt.trang_thai = (
            ThanhToan.TrangThai.THANH_CONG if thanh_cong else ThanhToan.TrangThai.THAT_BAI
        )
        tt.save(update_fields=["ma_phan_hoi", "trang_thai"])

        don = DonDatTour.objects.select_for_update().get(pk=tt.don_id)
        if thanh_cong and don.trang_thai == DonDatTour.TrangThai.CHO_THANH_TOAN:
            don.trang_thai = DonDatTour.TrangThai.DA_XAC_NHAN
            don.save(update_fields=["trang_thai"])
            transaction.on_commit(lambda: emails.gui_email_thanh_toan(don))
        elif thanh_cong and don.trang_thai == DonDatTour.TrangThai.DA_HUY:
            da_thanh_toan_truoc = ThanhToan.objects.filter(
                don=don, trang_thai=ThanhToan.TrangThai.THANH_CONG
            ).exclude(pk=tt.pk).exists()
            tong_da_thanh_toan = ThanhToan.objects.filter(
                don=don, trang_thai=ThanhToan.TrangThai.THANH_CONG
            ).aggregate(tong=Sum("so_tien"))["tong"] or tt.so_tien
            hoan, tao_moi = HoanTien.objects.select_for_update().get_or_create(
                don=don, defaults={"so_tien": tong_da_thanh_toan}
            )
            if not tao_moi and hoan.so_tien < tong_da_thanh_toan:
                hoan.so_tien = tong_da_thanh_toan
                hoan.save(update_fields=["so_tien"])
            if don.ma_giam_gia_id and not da_thanh_toan_truoc:
                MaGiamGia.objects.filter(pk=don.ma_giam_gia_id).update(
                    so_luot_da_dung=F("so_luot_da_dung") + 1
                )
            logger.warning(
                "VNPay succeeded for cancelled booking; refund required: order_id=%s",
                don.pk,
            )
        tt.don = don
    return "00", "Confirm Success", tt


THONG_BAO_LOI = {  # vnp_ResponseCode hay gặp -> câu dễ hiểu cho khách
    "00": "Thanh toán thành công.",
    "07": "Giao dịch bị nghi ngờ gian lận.",
    "09": "Thẻ/Tài khoản chưa đăng ký Internet Banking.",
    "10": "Xác thực thông tin thẻ sai quá 3 lần.",
    "11": "Hết thời gian chờ thanh toán.",
    "12": "Thẻ/Tài khoản bị khoá.",
    "13": "Nhập sai mật khẩu xác thực (OTP).",
    "24": "Bạn đã huỷ giao dịch.",
    "51": "Tài khoản không đủ số dư.",
    "65": "Vượt quá hạn mức giao dịch trong ngày.",
    "75": "Ngân hàng đang bảo trì.",
    "79": "Nhập sai mật khẩu thanh toán quá số lần quy định.",
}
