/* ============================================
   THÔNG BÁO - tạo từ ĐƠN ĐẶT TOUR THẬT của người đang đăng nhập
   (không lưu thông báo nào trên máy chủ; chỉ lưu "đã đọc" theo từng tài khoản)
   - Khách: đơn chờ thanh toán / đã xác nhận / đã huỷ / mời đánh giá
   - Admin: đơn chờ thu tiền / đơn đã đi xong cần đánh dấu hoàn thành
   ============================================ */
import { getMyBookings } from './bookingService';
import { formatCurrency } from '../data/mockData';
import { formatDate } from './tourService';

export const SU_KIEN_THONG_BAO = 'notificationChange';

// Dọn thông báo giả của bản cũ (lưu chung cho cả trình duyệt) còn sót trong máy người dùng
try {
  localStorage.removeItem('userNotifications');
} catch {
  /* không có localStorage: bỏ qua */
}

// "Đã đọc" lưu riêng cho từng email -> 2 tài khoản dùng chung máy không lẫn nhau
const khoaDaDoc = () => `thongBaoDaDoc:${localStorage.getItem('userEmail') || ''}`;

const layDaDoc = () => {
  try {
    return new Set(JSON.parse(localStorage.getItem(khoaDaDoc()) || '[]'));
  } catch {
    return new Set();
  }
};

export const danhDauDaDoc = (ids) => {
  const daDoc = layDaDoc();
  ids.forEach((id) => daDoc.add(id));
  try {
    localStorage.setItem(khoaDaDoc(), JSON.stringify([...daDoc]));
  } catch {
    /* trình duyệt chặn localStorage: bỏ qua, chỉ mất trạng thái đã đọc */
  }
  window.dispatchEvent(new Event(SU_KIEN_THONG_BAO));
};

const gio = (iso) =>
  new Date(iso).toLocaleString('vi-VN', {
    hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit', year: 'numeric',
  });

// "5 phút trước", "2 giờ trước", "3 ngày trước", quá 7 ngày -> ngày cụ thể
export const thoiGianTuongDoi = (iso) => {
  if (!iso) return '';
  const phut = Math.floor((Date.now() - new Date(iso).getTime()) / 60000);
  if (phut < 1) return 'Vừa xong';
  if (phut < 60) return `${phut} phút trước`;
  if (phut < 60 * 24) return `${Math.floor(phut / 60)} giờ trước`;
  if (phut < 60 * 24 * 7) return `${Math.floor(phut / 1440)} ngày trước`;
  return new Date(iso).toLocaleDateString('vi-VN');
};

const homNay = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

// Thời điểm thanh toán thành công gần nhất (để xếp thông báo "đã xác nhận")
const lucThanhToan = (don) => {
  const tt = (don.thanh_toan || []).filter((t) => t.trang_thai === 'THANH_CONG');
  return tt.length ? tt[tt.length - 1].thoi_gian : don.ngay_dat;
};

/* ---------- Khách hàng: mỗi đơn -> tối đa 1 thông báo theo trạng thái hiện tại ---------- */
export const thongBaoChoKhach = (dons) =>
  dons.map((don) => {
    // id gồm cả trạng thái: đơn đổi trạng thái -> thành thông báo MỚI (chưa đọc)
    const chung = { id: `${don.id}-${don.trang_thai}`, link: `/transaction/${don.id}` };
    const tour = `"${don.ten_tour}"`;
    switch (don.trang_thai) {
      case 'CHO_THANH_TOAN':
        return {
          ...chung, type: 'pending', thoiDiem: don.ngay_dat,
          title: `Đơn #${don.id} đang chờ thanh toán`,
          content: `${tour} — giữ chỗ đến ${gio(don.han_giu_cho)}. Quá hạn đơn sẽ tự huỷ.`,
        };
      case 'DA_XAC_NHAN':
        return {
          ...chung, type: 'booking', thoiDiem: lucThanhToan(don),
          title: `Đơn #${don.id} đã được xác nhận`,
          content: `${tour} khởi hành ngày ${formatDate(don.ngay_khoi_hanh)}. Chúc bạn có chuyến đi vui vẻ!`,
        };
      case 'HOAN_THANH':
        if (don.danh_gia) return null; // đã đánh giá rồi thì thôi nhắc
        return {
          ...chung, type: 'review', thoiDiem: `${don.ngay_ket_thuc}T18:00:00`,
          title: 'Mời bạn đánh giá chuyến đi',
          content: `Bạn thấy tour ${tour} thế nào? Đánh giá của bạn giúp khách khác chọn tour.`,
        };
      case 'DA_HUY':
        return {
          ...chung, type: 'cancel', thoiDiem: don.ngay_huy || don.han_giu_cho,
          title: `Đơn #${don.id} đã huỷ`,
          content: Number(don.so_tien_hoan) > 0
            ? `${tour} — số tiền được hoàn: ${formatCurrency(don.so_tien_hoan)}.`
            : `${tour} đã được huỷ.`,
        };
      default:
        return null;
    }
  }).filter(Boolean);

/* ---------- Admin: việc cần làm ---------- */
export const thongBaoChoAdmin = (choThuTien, daXacNhan) => [
  ...choThuTien.map((don) => ({
    id: `admin-${don.id}-CHO_THANH_TOAN`, type: 'pending', thoiDiem: don.ngay_dat,
    link: `/admin/customer/${don.id}`,
    title: `Đơn #${don.id} chờ thu tiền`,
    content: `${don.ho_ten_lien_he} · ${don.ten_tour} · ${formatCurrency(don.tong_tien)}`,
  })),
  ...daXacNhan
    .filter((don) => don.ngay_ket_thuc < homNay())
    .map((don) => ({
      id: `admin-${don.id}-CAN_HOAN_THANH`, type: 'review', thoiDiem: `${don.ngay_ket_thuc}T18:00:00`,
      link: `/admin/customer/${don.id}`,
      title: `Đơn #${don.id} đã đi xong`,
      content: `Tour "${don.ten_tour}" kết thúc ${formatDate(don.ngay_ket_thuc)} — hãy đánh dấu Hoàn thành.`,
    })),
];

// Lấy danh sách thông báo (mới nhất trước), gắn cờ isRead + chuỗi thời gian
export const layThongBao = async () => {
  if (localStorage.getItem('isLoggedIn') !== 'true') return [];
  let ds;
  if (localStorage.getItem('userRole') === 'admin') {
    const [choThuTien, daXacNhan] = await Promise.all([
      getMyBookings({ trang_thai: 'CHO_THANH_TOAN' }),
      getMyBookings({ trang_thai: 'DA_XAC_NHAN' }),
    ]);
    ds = thongBaoChoAdmin(choThuTien, daXacNhan);
  } else {
    ds = thongBaoChoKhach(await getMyBookings());
  }
  const daDoc = layDaDoc();
  return ds
    .sort((a, b) => new Date(b.thoiDiem) - new Date(a.thoiDiem))
    .slice(0, 20)
    .map((tb) => ({ ...tb, isRead: daDoc.has(tb.id), time: thoiGianTuongDoi(tb.thoiDiem) }));
};
