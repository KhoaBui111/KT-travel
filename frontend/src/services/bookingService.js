/* ============================================
   BOOKING SERVICE - đặt tour qua Backend API
   - quoteBooking : tính giá + kiểm tra chỗ (chưa lưu đơn)
   - createBooking: đặt tour thật (cần đăng nhập) -> lưu don_dat_tour + hanh_khach, trừ chỗ
   - getMyBookings / getBooking: xem đơn của tôi
   - startVnpayPayment / verifyVnpayReturn: thanh toán VNPay sandbox
   ============================================ */
import { gopLoi } from './authService';
import { xuLyLoiXacThuc } from './session';

const API_URL =
  process.env.REACT_APP_API_URL || 'https://kt-travel.onrender.com/api';

async function request(path, { method = 'GET', body, auth = true } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  const token = localStorage.getItem('authToken');
  if (auth && token) headers.Authorization = `Bearer ${token}`;
  let res;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error('Không kết nối được máy chủ. Vui lòng thử lại.');
  }
  const data = await res.json().catch(() => ({}));
  xuLyLoiXacThuc(res.status, data, Boolean(headers.Authorization)); // token hết hạn / bị khoá
  if (!res.ok) throw new Error(gopLoi(data)); // vd: "Chỉ còn 1 chỗ, không đủ cho 2 khách."
  return data;
}

// Giới tính trên form ('Nam' / 'Nữ') -> mã trong CSDL ('NAM' / 'NU')
const GIOI_TINH = { Nam: 'NAM', 'Nữ': 'NU', Khác: 'KHAC' };

// Ghép dữ liệu từ các bước đặt tour thành body gửi API
export function buildBookingPayload({ departureId, passengers, contact, paymentMethod, coupon }) {
  return {
    lich_khoi_hanh: departureId,
    hanh_khach: passengers.map((p) => ({
      ho_ten: p.fullName,
      ngay_sinh: p.birthDate, // 'YYYY-MM-DD'
      gioi_tinh: GIOI_TINH[p.gender] || null,
      // nhóm đã chọn -> backend báo lỗi nếu ngày sinh không khớp (không tự đổi nhóm)
      ...(p.loai && { nhom_du_kien: p.loai }),
    })),
    ...(contact && {
      ho_ten_lien_he: contact.fullName,
      sdt_lien_he: contact.phone,
      email_lien_he: contact.email,
    }),
    ...(paymentMethod && { phuong_thuc_tt: paymentMethod }),
    ...(coupon && { ma_giam_gia: coupon }),
  };
}

export const quoteBooking = (payload) =>
  request('/bookings/quote/', { method: 'POST', body: payload });

export const createBooking = (payload) =>
  request('/bookings/', { method: 'POST', body: payload });

// Đơn của tôi (admin: mọi đơn). Lọc: { trang_thai, q } -> /bookings/?trang_thai=..&q=..
// Mã giảm giá khách đang dùng được (còn hạn, còn lượt, chưa dùng)
export const getAvailableCoupons = () => request('/coupons/available/');

export const getMyBookings = (loc = {}) => {
  const qs = new URLSearchParams(
    Object.entries(loc).filter(([, v]) => v !== undefined && v !== null && v !== '')
  ).toString();
  return request(`/bookings/${qs ? `?${qs}` : ''}`);
};

export const getBooking = (id) => request(`/bookings/${id}/`);

let cancellationPolicyPromise;
export const getCancellationPolicy = () => {
  if (!cancellationPolicyPromise) {
    cancellationPolicyPromise = request('/bookings/cancellation-policy/', { auth: false })
      .catch((error) => {
        cancellationPolicyPromise = null;
        throw error;
      });
  }
  return cancellationPolicyPromise;
};

export const addFavorite = (id) => request(`/tours/${id}/favorite/`, { method: 'POST' });
export const removeFavorite = (id) => request(`/tours/${id}/favorite/`, { method: 'DELETE' });
export const getFavorites = () => request('/tours/favorites/');

// Huỷ đơn: xem trước phí huỷ (GET) rồi mới huỷ thật (POST)
export const previewCancel = (id) => request(`/bookings/${id}/cancel/`);

export const cancelBooking = (id, lyDo) =>
  request(`/bookings/${id}/cancel/`, { method: 'POST', body: { ly_do: lyDo || '' } });

// Tên hiển thị + class màu cho trạng thái đơn (dùng chung cho các trang)
export const TRANG_THAI_DON = {
  CHO_THANH_TOAN: { label: 'Chờ thanh toán', className: 'status-pending' },
  DA_XAC_NHAN: { label: 'Đã xác nhận', className: 'status-completed' },
  HOAN_THANH: { label: 'Hoàn thành', className: 'status-completed' },
  DA_HUY: { label: 'Đã huỷ', className: 'status-cancelled' },
};

export const PHUONG_THUC_TT = {
  VNPAY: 'VNPay',
  CHUYEN_KHOAN: 'Chuyển khoản ngân hàng',
  VAN_PHONG: 'Thanh toán tại văn phòng',
};

// VNPay: backend tạo link thanh toán có chữ ký -> trình duyệt chuyển sang trang VNPay
export const startVnpayPayment = async (id) => {
  const data = await request(`/bookings/${id}/vnpay/`, { method: 'POST' });
  window.location.assign(data.payment_url);
};

// VNPay trả khách về /payment/vnpay-return?vnp_... -> gửi nguyên tham số cho backend kiểm tra chữ ký
export const verifyVnpayReturn = (search) =>
  request(`/bookings/vnpay/return/${search}`, { auth: false });

// ----- Quản trị viên -----
// Đã thu tiền (chuyển khoản / tại văn phòng) -> đơn "Đã xác nhận"
export const confirmPayment = (id, maGiaoDich) =>
  request(`/bookings/${id}/confirm-payment/`, {
    method: 'POST',
    body: { ma_giao_dich: maGiaoDich || '' },
  });

// Tour đã đi xong -> đơn "Hoàn thành"
export const completeBooking = (id) =>
  request(`/bookings/${id}/complete/`, { method: 'POST' });

// Admin xác nhận đã hoàn tiền cho khách sau khi huỷ đơn
export const confirmRefund = (id, { phuong_thuc, ma_giao_dich }) =>
  request(`/bookings/${id}/refund/`, {
    method: 'POST',
    body: {
      phuong_thuc,
      ma_giao_dich: (ma_giao_dich || '').trim(),
    },
  });

// Thống kê doanh thu (admin). Không truyền tu/den -> 12 tháng gần nhất
export const getStats = (loc = {}) => {
  const qs = new URLSearchParams(Object.entries(loc).filter(([, v]) => v)).toString();
  return request(`/bookings/stats/${qs ? `?${qs}` : ''}`);
};

// ----- Đánh giá -----
// Khách đánh giá đơn đã HOÀN THÀNH (mỗi đơn 1 lần)
export const reviewBooking = (id, soSao, noiDung) =>
  request(`/bookings/${id}/review/`, {
    method: 'POST',
    body: { so_sao: soSao, noi_dung: noiDung || '' },
  });

// Admin gỡ đánh giá không phù hợp
export const deleteReview = (id) => request(`/bookings/${id}/review/`, { method: 'DELETE' });

// Quy tắc nhóm tuổi lấy từ bảng nhom_tuoi: [{ ten_nhom, tuoi_tu, tuoi_den, ty_le_gia, chiem_cho }]
export const getAgeGroups = () => request('/bookings/age-groups/', { auth: false });
