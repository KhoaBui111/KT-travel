import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { confirmPasswordReset } from '../../services/authService';
import { notify } from '../common/feedback';
import './LoginPage.css';

const ResetPasswordPage = () => {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const token = params.get('token') || '';

  const submit = async (event) => {
    event.preventDefault();
    if (password !== confirm) {
      setError('Mật khẩu xác nhận không khớp.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      await confirmPasswordReset(token, password);
      notify.success('Mật khẩu đã được đặt lại. Vui lòng đăng nhập lại.');
      navigate('/login', { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="login-page">
      <div className="login-card">
        <h1 className="login-title">Đặt lại mật khẩu</h1>
        {!token && <p className="login-alert login-alert-error">Link đặt lại mật khẩu không hợp lệ.</p>}
        {error && <p className="login-alert login-alert-error" role="alert">{error}</p>}
        <form className="login-form" onSubmit={submit}>
          <label className="form-label" htmlFor="new-password">Mật khẩu mới</label>
          <input id="new-password" className="form-input" type="password" minLength={8}
            required value={password} onChange={(event) => setPassword(event.target.value)} />
          <ul>
            <li>Ít nhất 8 ký tự</li>
            <li>Không quá giống email hoặc tên tài khoản</li>
            <li>Không dùng mật khẩu phổ biến hoặc chỉ gồm chữ số</li>
          </ul>
          <label className="form-label" htmlFor="confirm-password">Xác nhận mật khẩu</label>
          <input id="confirm-password" className="form-input" type="password" required
            value={confirm} onChange={(event) => setConfirm(event.target.value)} />
          <button className="login-btn" type="submit" disabled={!token || loading}>
            {loading ? 'Đang cập nhật...' : 'Đặt lại mật khẩu'}
          </button>
        </form>
        <p className="login-register-text"><Link to="/quen-mat-khau">Gửi lại email</Link></p>
      </div>
    </div>
  );
};

export default ResetPasswordPage;
