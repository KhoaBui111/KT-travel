import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { loginWithGoogle } from '../../services/authService';

/**
 * GoogleLoginButton - nút "Đăng nhập với Google" CHÍNH CHỦ (Google Identity Services).
 * Luồng: Google hiện cửa sổ chọn tài khoản -> trả về ID token (credential)
 *   -> POST /api/auth/google/ -> backend xác minh chữ ký với Google -> trả token của web.
 * Client ID là mã công khai (không phải mật khẩu): REACT_APP_GOOGLE_CLIENT_ID hoặc hằng số dưới.
 */
// Client ID của project Google Cloud "KT Travel" — mã CÔNG KHAI (Google gửi kèm trong trang web),
// KHÔNG phải Client secret. Muốn đổi thì đặt REACT_APP_GOOGLE_CLIENT_ID.
export const GOOGLE_CLIENT_ID =
  process.env.REACT_APP_GOOGLE_CLIENT_ID ||
  '858109866105-7l3bg4im26pu89b5dhvloo7tcfk42nf4.apps.googleusercontent.com';

let taiScript = null; // chỉ tải script Google 1 lần cho cả trang
const taiGoogle = () => {
  if (window.google?.accounts?.id) return Promise.resolve();
  if (!taiScript) {
    taiScript = new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = 'https://accounts.google.com/gsi/client';
      s.async = true;
      s.onload = resolve;
      s.onerror = () => {
        taiScript = null;
        reject(new Error('Không tải được Google. Kiểm tra mạng rồi thử lại.'));
      };
      document.head.appendChild(s);
    });
  }
  return taiScript;
};

// Google chỉ cho initialize() 1 lần mỗi trang. Mỗi nút đang hiển thị gắn hàm xử lý của nó vào đây.
let xuLyKetQua = null;
let daKhoiTao = false;
const khoiTao = () => {
  if (daKhoiTao) return;
  window.google.accounts.id.initialize({
    client_id: GOOGLE_CLIENT_ID,
    callback: (resp) => xuLyKetQua && xuLyKetQua(resp),
    ux_mode: 'popup',
    auto_select: false,
  });
  daKhoiTao = true;
};

const GoogleLoginButton = ({ text = 'continue_with' }) => {
  const navigate = useNavigate();
  const oNut = useRef(null);
  const [loi, setLoi] = useState('');
  const [dangXuLy, setDangXuLy] = useState(false);

  useEffect(() => {
    if (!GOOGLE_CLIENT_ID) return undefined;
    let conHieuLuc = true;
    // Google trả credential -> gửi backend. Lỗi hiện NGAY TRÊN TRANG (không chỉ alert, vì có
    // trình duyệt chặn hộp thoại -> người dùng tưởng nút "không bấm được").
    xuLyKetQua = async ({ credential }) => {
      setLoi('');
      setDangXuLy(true);
      try {
        const user = await loginWithGoogle(credential);
        navigate(user.role === 'admin' ? '/admin/dashboard' : '/');
      } catch (err) {
        if (conHieuLuc) setLoi(err.message); // vd: "Tài khoản đã bị khóa..."
      } finally {
        if (conHieuLuc) setDangXuLy(false);
      }
    };
    taiGoogle()
      .then(() => {
        if (!conHieuLuc || !oNut.current) return;
        khoiTao();
        window.google.accounts.id.renderButton(oNut.current, {
          theme: 'outline', size: 'large', text, shape: 'pill', locale: 'vi', width: 320,
          click_listener: () => setLoi(''),
        });
      })
      .catch((err) => conHieuLuc && setLoi(err.message));
    return () => {
      conHieuLuc = false;
    };
  }, [navigate, text]);

  if (!GOOGLE_CLIENT_ID) {
    return (
      <p style={{ textAlign: 'center', color: '#888', fontSize: '0.9rem' }}>
        Đăng nhập Google chưa được cấu hình.
      </p>
    );
  }
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6 }}>
      <div ref={oNut} />
      {dangXuLy && <small style={{ color: '#555' }}>Đang đăng nhập...</small>}
      {loi && (
        <small role="alert" style={{ color: '#e53935', textAlign: 'center', maxWidth: 340 }}>
          ⚠️ {loi}
        </small>
      )}
    </div>
  );
};

export default GoogleLoginButton;
