"""Nghiệp vụ đặt tour (dùng chung cho API báo giá và API đặt tour).

Quy tắc:
1. Nhóm tuổi của hành khách tính theo TUỔI TẠI NGÀY KHỞI HÀNH (bảng nhom_tuoi).
2. Đơn giá = giá người lớn của đợt khởi hành x ty_le_gia% của nhóm.
3. Số chỗ cần = số hành khách thuộc nhóm có chiem_cho = TRUE (em bé không chiếm chỗ).
4. Phải có >= 1 người lớn; số em bé <= số người lớn (mỗi em bé đi kèm 1 người lớn).
5. Chỉ đặt được đợt MO_BAN, chưa khởi hành, tour DANG_BAN, còn đủ chỗ.
6. Khi đặt thật: khoá dòng lich_khoi_hanh (SELECT ... FOR UPDATE) trong 1 transaction
   rồi mới kiểm tra + cộng so_cho_da_dat -> 2 người đặt cùng lúc không thể bán quá chỗ.

Huỷ đơn:
7. Chỉ huỷ được đơn CHO_THANH_TOAN / DA_XAC_NHAN và trước ngày khởi hành.
8. Đơn chưa thanh toán: huỷ miễn phí. Đơn đã thanh toán: phí = tổng tiền x ty_le_phi
   của chinh_sach_huy (theo loại ngày + số ngày báo trước); tiền hoàn = tổng - phí.
9. Huỷ xong trả lại chỗ cho lịch khởi hành (trừ so_cho_da_dat).
10. Đơn CHO_THANH_TOAN quá han_giu_cho bị hệ thống tự huỷ để nhả chỗ.
11. Huỷ đơn có tiền hoàn > 0 -> tạo 1 dòng hoan_tien CHO_HOAN; admin trả tiền xong -> DA_HOAN.

Thông tin chuyến đi:
12. Tên + SĐT nhân viên đi tour chỉ hiện cho khách khi còn <= SO_NGAY_HIEN_NHAN_VIEN ngày
    trước khởi hành (nhân viên hay bị đổi phút chót, hiện sớm khách dễ gọi nhầm người).
"""

from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from tours.models import LichKhoiHanh, PhanCong

from . import emails
from .models import (
    ChinhSachHuy,
    DanhGia,
    DonDatTour,
    HanhKhach,
    HoanTien,
    MaGiamGia,
    NhomTuoi,
    ThamSo,
    ThanhToan,
)

SO_KHACH_TOI_DA = 20
DON_TOI_THIEU_SAU_GIAM = Decimal("10000")
GIO_VIET_NAM = ZoneInfo("Asia/Ho_Chi_Minh")


def tinh_tuoi(ngay_sinh, tai_ngay):
    return tai_ngay.year - ngay_sinh.year - (
        (tai_ngay.month, tai_ngay.day) < (ngay_sinh.month, ngay_sinh.day)
    )


def tim_nhom(tuoi, cac_nhom):
    for nhom in cac_nhom:
        if nhom.tuoi_tu <= tuoi <= nhom.tuoi_den:
            return nhom
    return None


def ngay_hom_nay_viet_nam():
    return timezone.now().astimezone(GIO_VIET_NAM).date()


def lay_lich_mo_ban(ma_lkh, khoa_dong=False):
    qs = LichKhoiHanh.objects.select_related("tour")
    if khoa_dong:
        qs = qs.select_for_update()  # khoá dòng tới khi transaction kết thúc
    lkh = qs.filter(pk=ma_lkh).first()
    if lkh is None:
        raise ValidationError({"lich_khoi_hanh": "Không tìm thấy ngày khởi hành này."})
    if lkh.trang_thai != LichKhoiHanh.TrangThai.MO_BAN or lkh.tour.trang_thai != "DANG_BAN":
        raise ValidationError({"lich_khoi_hanh": "Ngày khởi hành này hiện không mở bán."})
    if lkh.ngay_khoi_hanh <= ngay_hom_nay_viet_nam():
        raise ValidationError({
            "lich_khoi_hanh": "Đã quá hạn đặt cho ngày khởi hành này, vui lòng chọn ngày khác."
        })
    return lkh


def bao_gia(lkh, hanh_khach):
    """Tính giá cho danh sách hành khách [{ho_ten, ngay_sinh, ...}] -> dict chi tiết."""
    if not hanh_khach:
        raise ValidationError({"hanh_khach": "Cần ít nhất 1 hành khách."})
    if len(hanh_khach) > SO_KHACH_TOI_DA:
        raise ValidationError({"hanh_khach": f"Mỗi đơn tối đa {SO_KHACH_TOI_DA} hành khách."})

    cac_nhom = list(NhomTuoi.objects.all())
    hom_nay = timezone.localdate()
    chi_tiet, dem = [], {"nguoi_lon": 0, "tre_em": 0, "em_be": 0}
    so_cho_can, tong = 0, Decimal(0)

    for i, hk in enumerate(hanh_khach, start=1):
        if hk["ngay_sinh"] > hom_nay:
            raise ValidationError({"hanh_khach": f"Hành khách {i}: ngày sinh không hợp lệ."})
        tuoi = tinh_tuoi(hk["ngay_sinh"], lkh.ngay_khoi_hanh)
        nhom = tim_nhom(tuoi, cac_nhom)
        if nhom is None:
            loi = f"Hành khách {i}: tuổi {tuoi} không thuộc nhóm nào."
            raise ValidationError({"hanh_khach": loi})
        du_kien = (hk.get("nhom_du_kien") or "").strip()
        if du_kien and du_kien != nhom.ten_nhom:
            raise ValidationError({"hanh_khach": (
                f"Hành khách {i} ({hk['ho_ten']}) được chọn là {du_kien}, nhưng ngày sinh "
                f"{hk['ngay_sinh']:%d/%m/%Y} ứng với {nhom.ten_nhom} ({tuoi} tuổi tại ngày khởi "
                f"hành). Vui lòng sửa ngày sinh hoặc đổi hành khách sang nhóm {nhom.ten_nhom}."
            )})
        don_gia = (lkh.gia_nguoi_lon * nhom.ty_le_gia / 100).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        )
        if nhom.ty_le_gia >= 100:
            dem["nguoi_lon"] += 1
        elif nhom.chiem_cho:
            dem["tre_em"] += 1
        else:
            dem["em_be"] += 1
        so_cho_can += 1 if nhom.chiem_cho else 0
        tong += don_gia
        chi_tiet.append({**hk, "nhom": nhom, "tuoi": tuoi, "don_gia": don_gia})

    if dem["nguoi_lon"] < 1:
        raise ValidationError({"hanh_khach": "Mỗi đơn cần ít nhất 1 người lớn (từ 12 tuổi)."})
    if dem["em_be"] > dem["nguoi_lon"]:
        raise ValidationError({"hanh_khach": "Mỗi em bé phải đi kèm 1 người lớn."})

    return {
        "chi_tiet": chi_tiet,
        "so_nguoi_lon": dem["nguoi_lon"],
        "so_tre_em": dem["tre_em"],
        "so_em_be": dem["em_be"],
        "so_cho_can": so_cho_can,
        "tong_tien": tong,
    }


def han_giu_cho(phuong_thuc, luc, ngay_khoi_hanh):
    if phuong_thuc == DonDatTour.PhuongThuc.VNPAY:
        han = luc + timedelta(minutes=ThamSo.lay_so("GIU_CHO_VNPAY_PHUT", 30))
    elif phuong_thuc == DonDatTour.PhuongThuc.CHUYEN_KHOAN:
        han = luc + timedelta(hours=ThamSo.lay_so("GIU_CHO_CHUYEN_KHOAN_GIO", 24))
    else:
        han = luc + timedelta(hours=ThamSo.lay_so("GIU_CHO_VAN_PHONG_GIO", 48))
    gioi_han = timezone.make_aware(
        datetime.combine(ngay_khoi_hanh - timedelta(days=1), time.max), GIO_VIET_NAM
    )
    return min(han, gioi_han)


@transaction.atomic
def dat_tour(tai_khoan, data):
    """Tạo đơn + hành khách và giữ chỗ. Trả về DonDatTour."""
    lkh = lay_lich_mo_ban(data["lich_khoi_hanh"], khoa_dong=True)
    gia = bao_gia(lkh, data["hanh_khach"])
    if gia["so_cho_can"] > lkh.con_cho:
        loi = f"Chỉ còn {lkh.con_cho} chỗ, không đủ cho {gia['so_cho_can']} khách."
        raise ValidationError({"lich_khoi_hanh": loi})

    ma_giam_gia = None
    so_tien_giam = Decimal(0)
    if data.get("ma_giam_gia"):
        ma_giam_gia = MaGiamGia.objects.select_for_update().filter(
            ma=data["ma_giam_gia"].strip().upper()
        ).first()
        so_tien_giam = tinh_tien_giam(
            data["ma_giam_gia"], gia["tong_tien"], tai_khoan, ma_giam_gia=ma_giam_gia
        )

    bay_gio = timezone.now()
    han_giu = han_giu_cho(data["phuong_thuc_tt"], bay_gio, lkh.ngay_khoi_hanh)
    if han_giu <= bay_gio:
        raise ValidationError({
            "lich_khoi_hanh": "Đã quá hạn đặt cho ngày khởi hành này, vui lòng chọn ngày khác."
        })
    don = DonDatTour.objects.create(
        tai_khoan=tai_khoan,
        lich_khoi_hanh=lkh,
        ho_ten_lien_he=data["ho_ten_lien_he"],
        sdt_lien_he=data["sdt_lien_he"],
        email_lien_he=data["email_lien_he"],
        so_nguoi_lon=gia["so_nguoi_lon"],
        so_tre_em=gia["so_tre_em"],
        so_em_be=gia["so_em_be"],
        tong_tien=gia["tong_tien"] - so_tien_giam,
        so_tien_giam=so_tien_giam,
        ma_giam_gia=ma_giam_gia,
        phuong_thuc_tt=data["phuong_thuc_tt"],
        ngay_dat=bay_gio,
        han_giu_cho=han_giu,
        ghi_chu=data.get("ghi_chu") or None,
    )
    HanhKhach.objects.bulk_create(
        HanhKhach(
            don=don,
            ho_ten=hk["ho_ten"],
            ngay_sinh=hk["ngay_sinh"],
            gioi_tinh=hk.get("gioi_tinh") or None,
            so_dien_thoai=hk.get("so_dien_thoai") or None,
            nhom=hk["nhom"],
            don_gia=hk["don_gia"],
        )
        for hk in gia["chi_tiet"]
    )
    if ma_giam_gia:
        MaGiamGia.objects.filter(pk=ma_giam_gia.pk).update(
            so_luot_da_dung=F("so_luot_da_dung") + 1
        )
    # Cộng số chỗ ngay trong CSDL (F-expression), không đọc-rồi-ghi ở Python
    LichKhoiHanh.objects.filter(pk=lkh.pk).update(
        so_cho_da_dat=F("so_cho_da_dat") + gia["so_cho_can"]
    )
    transaction.on_commit(lambda: emails.gui_email_dat_tour(don))
    return don


def ma_giam_gia_dang_co(tai_khoan=None):
    """Các mã khách đang dùng được: hoạt động, còn hạn (theo ngày VN), còn lượt,
    và tài khoản này chưa dùng (cùng điều kiện với tinh_tien_giam)."""
    hom_nay = ngay_hom_nay_viet_nam()
    qs = MaGiamGia.objects.filter(
        trang_thai=MaGiamGia.TrangThai.HOAT_DONG,
        ngay_bat_dau__lte=hom_nay,
        ngay_ket_thuc__gte=hom_nay,
    ).filter(
        Q(so_luot_toi_da__isnull=True) | Q(so_luot_da_dung__lt=F("so_luot_toi_da"))
    )
    if tai_khoan is not None:
        da_dung = DonDatTour.objects.filter(
            tai_khoan=tai_khoan, ma_giam_gia__isnull=False
        ).filter(
            ~Q(trang_thai=DonDatTour.TrangThai.DA_HUY)
            | Q(thanh_toan__trang_thai=ThanhToan.TrangThai.THANH_CONG)
        ).values("ma_giam_gia_id")
        qs = qs.exclude(pk__in=da_dung)
    return qs.order_by("ngay_ket_thuc", "ma")


def tinh_tien_giam(ma, tong_tien, tai_khoan=None, ma_giam_gia=None):
    """Validate a coupon and calculate a whole-VND discount."""
    code = (ma or "").strip().upper()
    coupon = ma_giam_gia or MaGiamGia.objects.filter(ma=code).first()
    if not coupon or coupon.trang_thai != MaGiamGia.TrangThai.HOAT_DONG:
        raise ValidationError({"ma_giam_gia": "Mã giảm giá không hợp lệ hoặc đang tạm dừng."})
    today = timezone.localdate()
    if not coupon.ngay_bat_dau <= today <= coupon.ngay_ket_thuc:
        raise ValidationError({"ma_giam_gia": "Mã giảm giá chưa có hiệu lực hoặc đã hết hạn."})
    if tong_tien < coupon.don_toi_thieu:
        raise ValidationError({"ma_giam_gia": "Đơn hàng chưa đạt giá trị tối thiểu của mã."})
    if (coupon.so_luot_toi_da is not None
            and coupon.so_luot_da_dung >= coupon.so_luot_toi_da):
        raise ValidationError({"ma_giam_gia": "Mã giảm giá đã hết lượt sử dụng."})
    da_dung = DonDatTour.objects.filter(
        tai_khoan=tai_khoan,
        ma_giam_gia=coupon,
    ).filter(
        ~Q(trang_thai=DonDatTour.TrangThai.DA_HUY)
        | Q(thanh_toan__trang_thai=ThanhToan.TrangThai.THANH_CONG)
    ).exists() if tai_khoan else False
    if da_dung:
        raise ValidationError({"ma_giam_gia": "Bạn đã sử dụng mã giảm giá này."})
    if coupon.loai == MaGiamGia.Loai.PHAN_TRAM:
        discount = (tong_tien * coupon.gia_tri / 100).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        )
        if coupon.giam_toi_da is not None:
            discount = min(discount, coupon.giam_toi_da)
    else:
        discount = coupon.gia_tri
    muc_giam_toi_da = max(Decimal(0), tong_tien - DON_TOI_THIEU_SAU_GIAM)
    return min(discount, muc_giam_toi_da)


# ======================= HUỶ ĐƠN =======================

HUY_DUOC = (DonDatTour.TrangThai.CHO_THANH_TOAN, DonDatTour.TrangThai.DA_XAC_NHAN)


def tinh_phi_huy(don, hom_nay=None):
    """Xem trước phí huỷ của 1 đơn -> dict (không thay đổi CSDL)."""
    hom_nay = hom_nay or timezone.localdate()
    lkh = don.lich_khoi_hanh
    if don.trang_thai not in HUY_DUOC:
        raise ValidationError({"detail": "Đơn này đã huỷ hoặc đã hoàn thành, không thể huỷ."})
    so_ngay = (lkh.ngay_khoi_hanh - hom_nay).days
    if so_ngay <= 0:
        raise ValidationError({"detail": "Tour đã khởi hành, không thể huỷ đơn."})

    da_thanh_toan = don.trang_thai == DonDatTour.TrangThai.DA_XAC_NHAN
    ty_le, phi = tinh_phi_theo_chinh_sach(lkh, don.tong_tien, hom_nay, da_thanh_toan)
    return {
        "so_ngay_truoc_khoi_hanh": so_ngay,
        "da_thanh_toan": da_thanh_toan,
        "ty_le_phi": ty_le,
        "phi_huy": phi,
        "so_tien_hoan": (don.tong_tien - phi) if da_thanh_toan else Decimal(0),
    }


def tinh_phi_theo_chinh_sach(lkh, tong_tien, hom_nay, da_thanh_toan=True):
    """Shared fee rule for cancellation previews and booking quotes."""
    so_ngay = (lkh.ngay_khoi_hanh - hom_nay).days
    if so_ngay <= 0:
        return Decimal(0), Decimal(0)
    ty_le = Decimal(0)
    if da_thanh_toan:
        cs = (
            ChinhSachHuy.objects.filter(loai_ngay=lkh.loai_ngay, so_ngay_tu__lte=so_ngay)
            .filter(Q(so_ngay_den__isnull=True) | Q(so_ngay_den__gte=so_ngay))
            .first()
        )
        ty_le = cs.ty_le_phi if cs else Decimal(100)  # không có chính sách -> mất 100%
    phi = (tong_tien * ty_le / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return ty_le, phi if da_thanh_toan else Decimal(0)


@transaction.atomic
def _huy_va_tra_cho(don, ly_do, phi_huy, so_tien_hoan, tu_dong=False):
    so_cho = don.hanh_khach.filter(nhom__chiem_cho=True).count()

    if don.trang_thai == DonDatTour.TrangThai.CHO_THANH_TOAN and don.ma_giam_gia_id:
        MaGiamGia.objects.filter(
            pk=don.ma_giam_gia_id, so_luot_da_dung__gt=0
        ).update(so_luot_da_dung=F("so_luot_da_dung") - 1)

    don.trang_thai = DonDatTour.TrangThai.DA_HUY
    don.ngay_huy = timezone.now()
    don.ly_do_huy = ly_do or None
    don.phi_huy = phi_huy
    don.so_tien_hoan = so_tien_hoan
    don.save(update_fields=["trang_thai", "ngay_huy", "ly_do_huy", "phi_huy", "so_tien_hoan"])
    LichKhoiHanh.objects.filter(pk=don.lich_khoi_hanh_id).update(
        so_cho_da_dat=F("so_cho_da_dat") - so_cho
    )
    if don.so_tien_hoan > 0:
        HoanTien.objects.create(don=don, so_tien=don.so_tien_hoan)
    transaction.on_commit(lambda: emails.gui_email_huy_don(don, tu_dong=tu_dong))
    return don


@transaction.atomic
def huy_don(ma_don, ly_do, hom_nay=None):
    """Huỷ đơn + trả chỗ. Khoá dòng đơn để không bị huỷ 2 lần cùng lúc."""
    don = DonDatTour.objects.select_for_update().select_related("lich_khoi_hanh").get(pk=ma_don)
    phi = tinh_phi_huy(don, hom_nay)
    return _huy_va_tra_cho(don, ly_do, phi["phi_huy"], phi["so_tien_hoan"])


@transaction.atomic
def _tu_huy_don_het_han(ma_don, han_kiem_tra):
    don = DonDatTour.objects.select_for_update().filter(
        pk=ma_don,
        trang_thai=DonDatTour.TrangThai.CHO_THANH_TOAN,
        han_giu_cho__lt=han_kiem_tra,
    ).first()
    if don is None:
        return False
    _huy_va_tra_cho(
        don,
        "Quá hạn giữ chỗ - hệ thống tự huỷ",
        Decimal(0),
        Decimal(0),
        tu_dong=True,
    )
    return True


def huy_don_qua_han():
    """Tự huỷ các đơn chưa thanh toán đã quá hạn giữ chỗ -> nhả chỗ. Trả về số đơn đã huỷ."""
    han_kiem_tra = timezone.now()
    het_han = DonDatTour.objects.filter(
        trang_thai=DonDatTour.TrangThai.CHO_THANH_TOAN,
        han_giu_cho__lt=han_kiem_tra,
    ).values_list("pk", flat=True)
    da_huy = sum(_tu_huy_don_het_han(ma_don, han_kiem_tra) for ma_don in het_han)
    _tu_dong_hoan_thanh_don_da_di()
    return da_huy


def _tu_dong_hoan_thanh_don_da_di(hom_nay=None):
    hom_nay = hom_nay or ngay_hom_nay_viet_nam()
    return DonDatTour.objects.filter(
        trang_thai=DonDatTour.TrangThai.DA_XAC_NHAN,
        lich_khoi_hanh__ngay_ket_thuc__lt=hom_nay,
    ).update(trang_thai=DonDatTour.TrangThai.HOAN_THANH)


# ---------------------------------------------------------------------------
# Quản trị viên xử lý đơn


@transaction.atomic
def xac_nhan_thanh_toan(ma_don, ma_giao_dich=None):
    """Admin xác nhận ĐÃ THU TIỀN (chuyển khoản / tại văn phòng; VNPay thì hệ thống tự làm).
    Ghi 1 dòng thanh_toan THANH_CONG và chuyển đơn sang DA_XAC_NHAN."""
    don = DonDatTour.objects.select_for_update().select_related("lich_khoi_hanh").get(pk=ma_don)
    if don.trang_thai != DonDatTour.TrangThai.CHO_THANH_TOAN:
        raise ValidationError({"detail": (
            f"Đơn đang ở trạng thái '{don.get_trang_thai_display()}', "
            "không cần xác nhận thanh toán."
        )})
    if don.lich_khoi_hanh.ngay_khoi_hanh <= ngay_hom_nay_viet_nam():
        raise ValidationError({"detail": "Tour đã khởi hành, không thể xác nhận thanh toán."})
    ma_giao_dich = (ma_giao_dich or "").strip() or None
    if ma_giao_dich and ThanhToan.objects.filter(ma_giao_dich=ma_giao_dich).exists():
        raise ValidationError(
            {"ma_giao_dich": "Mã giao dịch này đã được dùng cho lần thanh toán khác."}
        )
    ThanhToan.objects.create(
        don=don, so_tien=don.tong_tien, phuong_thuc=don.phuong_thuc_tt,
        ma_giao_dich=ma_giao_dich, trang_thai=ThanhToan.TrangThai.THANH_CONG,
    )
    don.trang_thai = DonDatTour.TrangThai.DA_XAC_NHAN
    don.save(update_fields=["trang_thai"])
    transaction.on_commit(lambda: emails.gui_email_thanh_toan(don))
    return don


@transaction.atomic
def hoan_thanh_don(ma_don, hom_nay=None):
    """Admin đánh dấu tour đã đi xong: DA_XAC_NHAN -> HOAN_THANH (khách mới được đánh giá)."""
    hom_nay = hom_nay or ngay_hom_nay_viet_nam()
    don = DonDatTour.objects.select_for_update().select_related("lich_khoi_hanh").get(pk=ma_don)
    if don.trang_thai == DonDatTour.TrangThai.HOAN_THANH:
        return don
    if don.trang_thai != DonDatTour.TrangThai.DA_XAC_NHAN:
        raise ValidationError(
            {"detail": "Chỉ đơn 'Đã xác nhận' mới chuyển sang 'Hoàn thành' được."}
        )
    if don.lich_khoi_hanh.ngay_khoi_hanh > hom_nay:
        raise ValidationError({"detail": "Tour chưa khởi hành, chưa thể đánh dấu hoàn thành."})
    don.trang_thai = DonDatTour.TrangThai.HOAN_THANH
    don.save(update_fields=["trang_thai"])
    return don


# ---------------------------------------------------------------------------
# Đánh giá tour


def danh_gia_don(don, so_sao, noi_dung=None):
    """Khách đánh giá đơn của mình: chỉ đơn HOAN_THANH, mỗi đơn 1 lần."""
    if don.trang_thai != DonDatTour.TrangThai.HOAN_THANH:
        raise ValidationError({"detail": "Chỉ đánh giá được sau khi tour đã hoàn thành."})
    if DanhGia.objects.filter(don=don).exists():
        raise ValidationError({"detail": "Đơn này đã được đánh giá."})
    noi_dung = (noi_dung or "").strip() or None
    return DanhGia.objects.create(don=don, so_sao=so_sao, noi_dung=noi_dung)


# ---------------------------------------------------------------------------
# Hoàn tiền


@transaction.atomic
def xac_nhan_da_hoan(ma_don, nguoi_xu_ly, phuong_thuc, ma_giao_dich=None):
    """Admin đã trả tiền cho khách -> chuyển dòng hoan_tien sang DA_HOAN."""
    hoan_tien = HoanTien.objects.select_for_update().filter(don_id=ma_don).first()
    if hoan_tien is None:
        raise ValidationError({"detail": "Đơn này không có khoản tiền nào cần hoàn."})
    if hoan_tien.trang_thai == HoanTien.TrangThai.DA_HOAN:
        raise ValidationError({"detail": "Đơn này đã được hoàn tiền rồi."})

    ma_giao_dich = (ma_giao_dich or "").strip() or None
    if ma_giao_dich and HoanTien.objects.filter(ma_giao_dich=ma_giao_dich).exclude(
        pk=hoan_tien.pk
    ).exists():
        raise ValidationError({
            "ma_giao_dich": "Mã giao dịch này đã được dùng cho khoản hoàn tiền khác."
        })

    hoan_tien.trang_thai = HoanTien.TrangThai.DA_HOAN
    hoan_tien.phuong_thuc = phuong_thuc
    hoan_tien.ma_giao_dich = ma_giao_dich
    hoan_tien.ngay_hoan = timezone.now()
    hoan_tien.nguoi_xu_ly = nguoi_xu_ly
    hoan_tien.save()
    transaction.on_commit(lambda: emails.gui_email_hoan_tien(hoan_tien))
    return hoan_tien


# ---------------------------------------------------------------------------
# Nhân viên đi tour (hiện cho khách)


def da_den_luc_hien_nhan_vien(lich_khoi_hanh, hom_nay=None):
    """Hiện nhân viên trong ngưỡng trước chuyến hoặc trong khoảng ngày đi - ngày về."""
    hom_nay = hom_nay or timezone.localdate()
    so_ngay_con_lai = (lich_khoi_hanh.ngay_khoi_hanh - hom_nay).days
    so_ngay_hien = ThamSo.lay_so("SO_NGAY_HIEN_NHAN_VIEN", 3)
    if not 0 <= so_ngay_hien <= 14:
        so_ngay_hien = 3
    trong_nguong = 0 <= so_ngay_con_lai <= so_ngay_hien
    dang_trong_chuyen = lich_khoi_hanh.ngay_khoi_hanh <= hom_nay <= lich_khoi_hanh.ngay_ket_thuc
    return trong_nguong or dang_trong_chuyen


def nhan_vien_cho_khach(lich_khoi_hanh, hom_nay=None):
    """Danh sách phân công (kèm nhân viên) khách được xem; chưa tới lúc thì trả danh sách rỗng."""
    if not da_den_luc_hien_nhan_vien(lich_khoi_hanh, hom_nay):
        return []
    return list(
        PhanCong.objects.filter(lich_khoi_hanh=lich_khoi_hanh).select_related("nhan_vien")
    )
