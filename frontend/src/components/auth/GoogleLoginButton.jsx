import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { loginWithGoogle } from '../../services/authService';

/**
 * GoogleLoginButton - nút "Đăng nhập với Google" CHÍNH CHỦ (Google Identity Services).
 * Luồng: Google hiện cửa sổ chọn tài khoản -> trả về ID token (credential)
 *   -> POST /api/auth/google/ -> backend xác minh chữ ký với Google -> trả token của web.
 * Client ID là mã công khai (không phải mật khẩu): REACT_APP_GOOGLE_CLIENT_ID hoặc hằng số dưới.
 */
export const GOOGLE_CLIENT_ID = process.env.REACT_APP_GOOGLE_CLIENT_ID || '';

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

const GoogleLoginButton = ({ text = 'continue_with' }) => {
  const navigate = useNavigate();
  const oNut = useRef(null);
  const [loi, setLoi] = useState('');

  useEffect(() => {
    if (!GOOGLE_CLIENT_ID) return undefined;
    let conHieuLuc = true;
    taiGoogle()
      .then(() => {
        if (!conHieuLuc || !oNut.current) return;
        window.google.accounts.id.initialize({
          client_id: GOOGLE_CLIENT_ID,
          callback: async ({ credential }) => {
            try {
              const user = await loginWithGoogle(credential);
              navigate(user.role === 'admin' ? '/admin/dashboard' : '/');
            } catch (err) {
              alert(err.message); // vd: "Tài khoản đã bị khóa..."
            }
          },
        });
        window.google.accounts.id.renderButton(oNut.current, {
          theme: 'outline', size: 'large', text, shape: 'pill', locale: 'vi', width: 320,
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
      {loi && <small style={{ color: '#e53935' }}>{loi}</small>}
    </div>
  );
};

export default GoogleLoginButton;
