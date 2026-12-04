/* ============================================
   TOUR SERVICE - gọi Backend API (Django REST Framework)
   Base URL lấy từ biến môi trường REACT_APP_API_URL
   ============================================ */

import { xuLyLoiXacThuc } from './session';
import { chuanHoaLichTrinh } from '../utils/tripFormatters';

const API_URL =
  process.env.REACT_APP_API_URL || 'https://kt-travel.onrender.com/api';

// Hàm chung: gửi request, đổi kết quả sang JSON, ném lỗi nếu mã 4xx/5xx
async function request(path, options = {}) {
  const headers = { 'Content-Type': 'application/json' };
  // Thêm / sửa / xoá tour cần token của tài khoản QUAN_TRI (lưu khi đăng nhập)
  // (GET công khai thì không gửi token, trừ khi gọi với auth: true như trang admin)
  const token = localStorage.getItem('authToken');
  if (token && (options.auth || (options.method && options.method !== 'GET'))) {
    headers.Authorization = `Bearer ${token}`;
  }
  const { auth, ...fetchOptions } = options;
  const res = await fetch(`${API_URL}${path}`, { ...fetchOptions, headers });

  if (res.status === 204) return null; // DELETE thành công, không có nội dung

  const data = await res.json();
  xuLyLoiXacThuc(res.status, data, Boolean(headers.Authorization)); // token hết hạn / bị khoá
  if (!res.ok) throw data; // 400: { ten_truong: ['lỗi'] } · 401/403/404: { detail: '...' }
  return data;
}

export const getTours = () => request('/tours/', {
  auth: Boolean(localStorage.getItem('authToken')),
});
// Trang admin: lấy cả tour Ngừng bán (cần token QUAN_TRI)
export const getAllToursAdmin = () => request('/tours/?tat_ca=1', { auth: true });
// Đổi trạng thái bán: 'DANG_BAN' | 'NGUNG_BAN'
export const setTourStatus = (id, status) => updateTour(id, { status });
export const getTour = (id) => request(`/tours/${id}/`, {
  auth: Boolean(localStorage.getItem('authToken')),
});
// Đánh giá công khai của tour: { rating, review_count, so_sao: {1..5}, results: [...] }
export const getTourReviews = (id) => request(`/tours/${id}/reviews/`);
export const createTour = (tour) =>
  request('/tours/', { method: 'POST', body: JSON.stringify(tour) });
export const updateTour = (id, tour) =>
  request(`/tours/${id}/`, { method: 'PATCH', body: JSON.stringify(tour) });
export const deleteTour = (id) => request(`/tours/${id}/`, { method: 'DELETE' });

// Đổi lỗi trả về từ API thành danh sách câu dễ đọc
export const errorMessages = (err) => {
  if (!err || typeof err !== 'object') return ['Không kết nối được máy chủ.'];
  if (err.detail) return [err.detail];
  return Object.entries(err).map(([field, msgs]) =>
    `${field}: ${Array.isArray(msgs) ? msgs.join(', ') : msgs}`
  );
};

/* ============================================
   DÀNH CHO TRANG KHÁCH (Trang chủ, Tìm kiếm, Chi tiết)
   API có: id, name, price, duration, departure, airline, description,
   highlights, dates (YYYY-MM-DD), gallery, image (ảnh đầu tiên),
   departures: [{ id, date, seats_total, seats_booked, seats_left, status }]
   (cùng thứ tự với dates; seats_left = số chỗ còn lại của ngày đó).
   toPublicTour() bù các trường còn trống và đổi ngày sang dd/mm/yyyy.
   ============================================ */
export const DEFAULT_IMAGE =
  'https://images.unsplash.com/photo-1488646953014-85cb44e25828?w=600&h=400&fit=crop';

// "2026-12-20" -> "20/12/2026" (giữ nguyên nếu không đúng định dạng ISO)
export const formatDate = (iso) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || '');
  return m ? `${m[3]}/${m[2]}/${m[1]}` : iso;
};

// Hôm nay dạng 'YYYY-MM-DD' theo giờ máy người dùng (so sánh chuỗi được vì cùng định dạng)
const homNayISO = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

export const toPublicTour = (t) => {
  const image = t.image || DEFAULT_IMAGE;
  // Khách chỉ thấy ngày khởi hành SAU hôm nay (backend cũng chặn đặt ngày đã qua)
  const departures = (t.departures || []).filter((d) => d.date > homNayISO());
  return {
    ...t,
    image,
    gallery: t.gallery?.length ? t.gallery : [image],
    airline: t.airline || 'Đang cập nhật',
    country: t.country || TRONG_NUOC,
    durationDays: t.durationDays ?? (parseInt(t.duration, 10) || 0), // "5 ngày 4 đêm" -> 5
    dates: departures.map((d) => formatDate(d.date)), // dates[i] luôn khớp departures[i]
    departures,
    description: t.description || 'Lịch trình chi tiết đang được cập nhật.',
    moTaGoc: t.description || '', // mô tả thật (không có câu mặc định) -> dùng để tìm kiếm
    highlights: t.highlights || [],
    includes: t.includes || '',
    excludes: t.excludes || '',
    what_to_bring: t.what_to_bring || '',
    notes: t.notes || '',
    itinerary: chuanHoaLichTrinh(t.itinerary),
  };
};

// Tour trong nước = quốc gia "Việt Nam" (cột quoc_gia); còn lại là tour nước ngoài
export const TRONG_NUOC = 'Việt Nam';
export const laTrongNuoc = (tour) => (tour.country || TRONG_NUOC) === TRONG_NUOC;

// Menu "Tour trong nước / ngoài nước" ở Header, dựng từ tour đang bán:
// trong nước -> các điểm đến, ngoài nước -> các quốc gia. Tải 1 lần rồi dùng lại.
let menuPromise = null;
export const getTourMenu = () => {
  if (!menuPromise) {
    const duyNhat = (ds) => [...new Set(ds.filter(Boolean))].sort((a, b) => a.localeCompare(b, 'vi'));
    menuPromise = getPublicTours()
      .then((tours) => ({
        domestic: duyNhat(tours.filter(laTrongNuoc).map((t) => t.destination)),
        international: duyNhat(tours.filter((t) => !laTrongNuoc(t)).map((t) => t.country)),
      }))
      .catch((err) => {
        menuPromise = null; // lỗi mạng -> lần mở menu sau thử lại
        throw err;
      });
  }
  return menuPromise;
};

export const getPublicTours = () =>
  getTours().then((list) => list.map(toPublicTour));
export const getPublicTour = (id) => getTour(id).then(toPublicTour);
