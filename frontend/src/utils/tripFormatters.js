/* ============================================
   Các hàm định dạng & chuẩn hoá dữ liệu chuyến đi, vé điện tử
   ============================================ */

/** Tách chuỗi nhiều dòng thành mảng các dòng không rỗng */
export const tachDong = (chuoi) => {
  if (typeof chuoi !== 'string') return [];
  return chuoi
    .split(/\r?\n/)
    .map((dong) => dong.trim())
    .filter(Boolean);
};

/** Chuẩn hoá giờ tập trung ("05:30:00" hoặc "05:30") -> "05:30" */
export const formatGio = (gio) => {
  if (!gio) return '';
  const match = /^(\d{2}:\d{2})/.exec(String(gio).trim());
  return match ? match[1] : String(gio).trim();
};

/** Ngày ISO -> dd/mm/yyyy */
export const formatNgay = (iso) => {
  if (!iso) return '—';
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso).trim());
  if (match) return `${match[3]}/${match[2]}/${match[1]}`;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? String(iso) : d.toLocaleDateString('vi-VN');
};

/** Cộng/trừ ngày trên chuỗi ISO YYYY-MM-DD (UTC, không lệch múi giờ) */
export const congNgayISO = (iso, soNgay) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || '').trim());
  if (!m) return '';
  const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]) + soNgay));
  return d.toISOString().slice(0, 10);
};

/** Tách số đêm từ chuỗi thời lượng ("5 ngày 4 đêm" -> 4, "1 ngày 0 đêm" -> 0, "1 ngày" -> 0) */
export const parseSoDem = (duration) => {
  if (!duration || typeof duration !== 'string') return null;
  const nums = Array.from(duration.matchAll(/\d+/g), (m) => Number(m[0]));
  if (nums.length >= 2) return Math.max(0, nums[1]);
  if (nums.length === 1) return Math.max(0, nums[0] - 1);
  return null;
};

/** Ngày giờ ISO -> HH:mm dd/mm/yyyy */
export const formatNgayGio = (iso) => {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  return d.toLocaleString('vi-VN', {
    hour: '2-digit',
    minute: '2-digit',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  });
};

/** Chuẩn hoá mảng lịch trình (chấp nhận cả key tiếng Anh & tiếng Việt) và sắp theo ngày */
export const chuanHoaLichTrinh = (ds) => {
  if (!Array.isArray(ds)) return [];
  return ds
    .map((item, idx) => ({
      day: Number(item?.day ?? item?.ngay_thu ?? idx + 1),
      title: (item?.title ?? item?.tieu_de ?? '').trim(),
      content: (item?.content ?? item?.noi_dung ?? '').trim(),
      meals: (item?.meals ?? item?.bua_an ?? '').trim(),
    }))
    .filter((item) => item.title || item.content || item.meals)
    .sort((a, b) => a.day - b.day);
};

export const VAI_TRO_NHAN_VIEN = {
  HUONG_DAN_VIEN: 'Hướng dẫn viên',
  GIAM_SAT: 'Giám sát tour',
  DIEU_HANH: 'Trực điều hành',
};

export const PHUONG_THUC_HOAN = {
  CHUYEN_KHOAN: 'Chuyển khoản',
  VNPAY: 'Hoàn qua VNPay',
  TIEN_MAT: 'Tiền mặt tại văn phòng',
};

export const TRANG_THAI_HOAN = {
  CHO_HOAN: { label: 'Chờ hoàn tiền', className: 'refund-pending' },
  DA_HOAN: { label: 'Đã hoàn tiền', className: 'refund-done' },
};
