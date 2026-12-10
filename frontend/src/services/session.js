/* ============================================
   PHIÊN ĐĂNG NHẬP (lưu trong localStorage)
   - xoaPhienDangNhap(): đăng xuất ở trình duyệt (Header, Sidebar, hết phiên đều dùng)
   - xuLyLoiXacThuc(): API trả 401 khi ĐÃ gửi token -> token hết hạn / tài khoản bị khoá
       -> xoá phiên, nhớ lý do, đưa về trang Đăng nhập (trang đó hiện lý do cho người dùng)
   ============================================ */

const KHOA_PHIEN = [
  'isLoggedIn', 'authToken', 'userEmail', 'userName', 'userRole', 'dungMkTam',
];
const KHOA_LY_DO = 'lyDoDangXuat'; // sessionStorage: lý do bị đăng xuất, LoginPage đọc rồi xoá

export const xoaPhienDangNhap = () => {
  KHOA_PHIEN.forEach((k) => localStorage.removeItem(k));
  window.dispatchEvent(new Event('authChange')); // Header / trang khác cập nhật lại
};

// Gọi sau mỗi request. coGuiToken: request đó có kèm header Authorization không
export const xuLyLoiXacThuc = (status, data, coGuiToken) => {
  if (status !== 401 || !coGuiToken) return;
  xoaPhienDangNhap();
  const lyDo = (data && data.detail) || 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.';
  try {
    sessionStorage.setItem(KHOA_LY_DO, lyDo);
  } catch {
    /* trình duyệt chặn sessionStorage: vẫn đăng xuất, chỉ không hiện lý do */
  }
  if (window.location.pathname !== '/login') window.location.assign('/login');
};

// LoginPage gọi 1 lần: lấy lý do bị đăng xuất (nếu có) rồi xoá
export const layLyDoDangXuat = () => {
  try {
    const lyDo = sessionStorage.getItem(KHOA_LY_DO);
    sessionStorage.removeItem(KHOA_LY_DO);
    return lyDo;
  } catch {
    return null;
  }
};
