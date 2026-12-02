/* ============================================
   AUTH SERVICE - đăng ký / đăng nhập qua Backend API
   Backend lưu tài khoản vào bảng tai_khoan (PostgreSQL),
   mật khẩu được băm ở backend, frontend KHÔNG lưu mật khẩu.
   ============================================ */

const API_URL =
  process.env.REACT_APP_API_URL || 'https://kt-travel.onrender.com/api';

async function request(path, body, token) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`; // gửi kèm token khi cần đăng nhập
  let res;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error('Không kết nối được máy chủ. Kiểm tra backend đã chạy chưa.');
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(gopLoi(data));
  return data;
}

// Gộp lỗi DRF { email: ['...'], non_field_errors: ['...'] } thành 1 chuỗi để hiển thị
export function gopLoi(data) {
  if (!data || typeof data !== 'object') return 'Có lỗi xảy ra, vui lòng thử lại.';
  if (data.detail) return data.detail;
  const dong = Object.values(data).flat().filter((x) => typeof x === 'string');
  return dong.length ? dong.join('\n') : 'Có lỗi xảy ra, vui lòng thử lại.';
}

// Đăng ký: { email, matKhau, hoTen, soDienThoai } -> tài khoản vừa tạo
export const register = ({ email, matKhau, hoTen, soDienThoai }) =>
  request('/auth/register/', {
    email,
    mat_khau: matKhau,
    ho_ten: hoTen,
    so_dien_thoai: soDienThoai || null,
  });

// Đăng nhập: lưu token + thông tin hiển thị vào localStorage
// (giữ các key cũ isLoggedIn/userName/userRole để Header, Sidebar... chạy như trước)
export async function login(email, matKhau) {
  const { token, tai_khoan: tk } = await request('/auth/login/', {
    email,
    mat_khau: matKhau,
  });
  return luuDangNhap(token, tk);
}

// Đăng nhập Google: gửi ID token (credential) Google cấp cho backend xác minh -> token của web
export async function loginWithGoogle(credential) {
  const { token, tai_khoan: tk } = await request('/auth/google/', { credential });
  return luuDangNhap(token, tk);
}

function luuDangNhap(token, tk) {
  const role = tk.vai_tro === 'QUAN_TRI' ? 'admin' : 'user';
  localStorage.setItem('authToken', token);
  localStorage.setItem('isLoggedIn', 'true');
  localStorage.setItem('userEmail', tk.email);
  localStorage.setItem('userName', tk.ho_ten);
  localStorage.setItem('userRole', role);
  window.dispatchEvent(new Event('authChange'));
  return { ...tk, role };
}

// Đổi mật khẩu của tài khoản đang đăng nhập (cần token)
export function changePassword(matKhauCu, matKhauMoi) {
  const token = localStorage.getItem('authToken');
  if (!token) {
    return Promise.reject(new Error('Phiên đăng nhập đã hết. Vui lòng đăng nhập lại.'));
  }
  return request(
    '/auth/change-password/',
    { mat_khau_cu: matKhauCu, mat_khau_moi: matKhauMoi },
    token
  );
}

// ----- Quản trị viên quản lý tài khoản (cần token QUAN_TRI) -----
async function adminRequest(path, { method = 'GET', body } = {}) {
  const token = localStorage.getItem('authToken');
  let res;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method,
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error('Không kết nối được máy chủ. Vui lòng thử lại.');
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(gopLoi(data));
  return data;
}

// Danh sách tài khoản. Lọc: { q, vai_tro, trang_thai }
export const listUsers = (loc = {}) => {
  const qs = new URLSearchParams(Object.entries(loc).filter(([, v]) => v)).toString();
  return adminRequest(`/auth/users/${qs ? `?${qs}` : ''}`);
};

// Đổi vai trò / trạng thái: { vai_tro: 'QUAN_TRI' } hoặc { trang_thai: 'BI_KHOA' }
export const updateUser = (id, thayDoi) =>
  adminRequest(`/auth/users/${id}/`, { method: 'PATCH', body: thayDoi });

// Cấp mật khẩu tạm -> { mat_khau_tam } (chỉ hiện 1 lần, CSDL chỉ lưu bản băm)
export const resetUserPassword = (id) =>
  adminRequest(`/auth/users/${id}/reset-password/`, { method: 'POST' });

// XOÁ VĨNH VIỄN (chỉ khách chưa có đơn). xacNhan = gõ lại đúng email của tài khoản
export const deleteUser = (id, xacNhan) =>
  adminRequest(`/auth/users/${id}/`, { method: 'DELETE', body: { xac_nhan: xacNhan } });

// Thông tin tài khoản đang đăng nhập: { ma_tk, email, ho_ten, so_dien_thoai, vai_tro, ... }
export const getMe = () => adminRequest('/auth/me/');

// Khách tự huỷ tài khoản. xacNhan = mật khẩu (tài khoản Google chưa có mật khẩu: email)
export const deleteMyAccount = (xacNhan) =>
  adminRequest('/auth/me/', { method: 'DELETE', body: { xac_nhan: xacNhan } });
