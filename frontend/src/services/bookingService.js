/* ============================================
   BOOKING SERVICE - đặt tour qua Backend API
   - quoteBooking : tính giá + kiểm tra chỗ (chưa lưu đơn)
   - createBooking: đặt tour thật (cần đăng nhập) -> lưu don_dat_tour + hanh_khach, trừ chỗ
   - getMyBookings / getBooking: xem đơn của tôi
   ============================================ */
import { gopLoi } from './authService';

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
  if (!res.ok) throw new Error(gopLoi(data)); // vd: "Chỉ còn 1 chỗ, không đủ cho 2 khách."
  return data;
}

// Giới tính trên form ('Nam' / 'Nữ') -> mã trong CSDL ('NAM' / 'NU')
const GIOI_TINH = { Nam: 'NAM', 'Nữ': 'NU', Khác: 'KHAC' };

// Ghép dữ liệu từ các bước đặt tour thành body gửi API
export function buildBookingPayload({ departureId, passengers, contact, paymentMethod }) {
  return {
    lich_khoi_hanh: departureId,
    hanh_khach: passengers.map((p) => ({
      ho_ten: p.fullName,
      ngay_sinh: p.birthDate, // 'YYYY-MM-DD'
      gioi_tinh: GIOI_TINH[p.gender] || null,
    })),
    ...(contact && {
      ho_ten_lien_he: contact.fullName,
      sdt_lien_he: contact.phone,
      email_lien_he: contact.email,
    }),
    ...(paymentMethod && { phuong_thuc_tt: paymentMethod }),
  };
}

export const quoteBooking = (payload) =>
  request('/bookings/quote/', { method: 'POST', body: payload, auth: false });

export const createBooking = (payload) =>
  request('/bookings/', { method: 'POST', body: payload });

export const getMyBookings = () => request('/bookings/');

export const getBooking = (id) => request(`/bookings/${id}/`);
