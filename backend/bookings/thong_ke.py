"""Thống kê doanh thu cho Dashboard quản trị.

Cách tính (để giải thích được trong báo cáo):
  - Tiền thu      = tổng thanh_toan THANH_CONG có thời gian trong khoảng [tu, den]
  - Tiền hoàn     = tổng so_tien_hoan của đơn DA_HUY có ngày huỷ trong khoảng
  - Doanh thu thuần = Tiền thu - Tiền hoàn
  - Số đơn / số khách: theo ngày đặt (ngay_dat) trong khoảng
Ngày tính theo giờ Việt Nam (GMT+7), không theo UTC của máy chủ.
"""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth

from .models import DonDatTour, HanhKhach, ThanhToan

GIO_VN = ZoneInfo("Asia/Ho_Chi_Minh")


def _moc(tu, den):
    """[00:00 ngày tu, 00:00 ngày sau ngày den) theo giờ VN."""
    return (datetime.combine(tu, time.min, tzinfo=GIO_VN),
            datetime.combine(den + timedelta(days=1), time.min, tzinfo=GIO_VN))


def khoang_mac_dinh(hom_nay=None):
    """12 tháng gần nhất: từ ngày 1 của tháng cách đây 11 tháng tới hôm nay."""
    hom_nay = hom_nay or datetime.now(GIO_VN).date()
    nam, thang = divmod(hom_nay.year * 12 + hom_nay.month - 1 - 11, 12)
    return date(nam, thang + 1, 1), hom_nay


def _cac_thang(tu, den):
    ds, y, m = [], tu.year, tu.month
    while (y, m) <= (den.year, den.month):
        ds.append(f"{y}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return ds


def _tong(qs, truong):
    return int(qs.aggregate(t=Sum(truong))["t"] or 0)  # không có dòng nào -> None -> 0


def thong_ke(tu, den):
    bat_dau, ket_thuc = _moc(tu, den)
    tt = ThanhToan.objects.filter(
        trang_thai=ThanhToan.TrangThai.THANH_CONG, thoi_gian__gte=bat_dau, thoi_gian__lt=ket_thuc
    )
    hoan = DonDatTour.objects.filter(
        trang_thai=DonDatTour.TrangThai.DA_HUY, ngay_huy__gte=bat_dau, ngay_huy__lt=ket_thuc,
        so_tien_hoan__gt=0,
    )
    don = DonDatTour.objects.filter(ngay_dat__gte=bat_dau, ngay_dat__lt=ket_thuc)

    tien_thu, tien_hoan = _tong(tt, "so_tien"), _tong(hoan, "so_tien_hoan")

    # --- theo tháng (gom nhóm trong CSDL bằng TruncMonth, múi giờ VN) ---
    thang = {k: {"thang": k, "tien_thu": 0, "tien_hoan": 0, "so_don": 0}
             for k in _cac_thang(tu, den)}

    def gop(qs, truong_tg, ten, bieu_thuc):
        for d in (qs.annotate(t=TruncMonth(truong_tg, tzinfo=GIO_VN))
                  .values("t").annotate(v=bieu_thuc).order_by()):
            k = d["t"].strftime("%Y-%m")
            if k in thang:
                thang[k][ten] = int(d["v"] or 0)

    gop(tt, "thoi_gian", "tien_thu", Sum("so_tien"))
    gop(hoan, "ngay_huy", "tien_hoan", Sum("so_tien_hoan"))
    gop(don, "ngay_dat", "so_don", Count("ma_don"))
    for v in thang.values():
        v["doanh_thu"] = v["tien_thu"] - v["tien_hoan"]

    # --- top tour theo tiền thu ---
    top_tour = [
        {"ma_tour": d["don__lich_khoi_hanh__tour"],
         "ten_tour": d["don__lich_khoi_hanh__tour__ten_tour"],
         "tien_thu": int(d["tien"]), "so_don": d["so_don"]}
        for d in tt.values("don__lich_khoi_hanh__tour", "don__lich_khoi_hanh__tour__ten_tour")
        .annotate(tien=Sum("so_tien"), so_don=Count("don", distinct=True))
        .order_by("-tien", "don__lich_khoi_hanh__tour")[:5]
    ]

    theo_phuong_thuc = {
        d["phuong_thuc"]: int(d["tien"])
        for d in tt.values("phuong_thuc").annotate(tien=Sum("so_tien")).order_by()
    }
    theo_trang_thai = {
        d["trang_thai"]: d["n"]
        for d in don.values("trang_thai").annotate(n=Count("ma_don")).order_by()
    }
    so_khach = HanhKhach.objects.filter(don__in=don.exclude(
        trang_thai=DonDatTour.TrangThai.DA_HUY)).count()

    return {
        "tu": tu, "den": den,
        "tien_thu": tien_thu,
        "tien_hoan": tien_hoan,
        "doanh_thu": tien_thu - tien_hoan,
        "so_don": sum(theo_trang_thai.values()),
        "so_khach": so_khach,
        "theo_trang_thai": theo_trang_thai,
        "theo_phuong_thuc": theo_phuong_thuc,
        "theo_thang": list(thang.values()),
        "top_tour": top_tour,
    }
