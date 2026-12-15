import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { requestPasswordReset } from '../../services/authService';
import './LoginPage.css';

const MESSAGE = 'Đã gửi yêu cầu. Nếu email có tài khoản, link đặt lại mật khẩu đã được gửi vào email '
  + '(hiệu lực 30 phút). Nếu không nhận được, quản trị viên sẽ liên hệ qua số điện thoại.';

const ForgotPasswordPage = () => {
  const [email, setEmail] = useState('');
  const [hoTen, setHoTen] = useState('');
  const [soDienThoai, setSoDienThoai] = useState('');
  const [lyDo, setLyDo] = useState('');
  const [cooldown, setCooldown] = useState(0);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  React.useEffect(() => {
    if (!cooldown) return undefined;
    const timer = window.setTimeout(() => setCooldown(cooldown - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [cooldown]);

  const submit = async (event) => {
    event.preventDefault();
    if (cooldown) return;
    setError('');
    setCooldown(60);
    try {
      const res = await requestPasswordReset({
        email: email.trim(),
        ho_ten: hoTen.trim(),
        so_dien_thoai: soDienThoai.trim(),
        ly_do: lyDo.trim(),
      });
      setMessage((res && res.detail) || MESSAGE);
    } catch (err) {
      setCooldown(0);
      setError(err.message);
    }
  };

  return (
    <div className="login-page">
      <div className="login-card">
        <h1 className="login-title">Quên mật khẩu</h1>
        <p className="login-subtitle">Gửi yêu cầu để quản trị viên liên hệ hỗ trợ.</p>
        {message && <p role="status">{message}</p>}
        {error && <p className="login-alert login-alert-error" role="alert">{error}</p>}
        <form className="login-form" onSubmit={submit}>
          <label className="form-label" htmlFor="reset-email">Email</label>
          <input id="reset-email" className="form-input" type="email" required
            value={email} onChange={(event) => setEmail(event.target.value)} />
          <label className="form-label" htmlFor="reset-name">Họ tên</label>
          <input id="reset-name" className="form-input" type="text" maxLength={100} required
            value={hoTen} onChange={(event) => setHoTen(event.target.value)} />
          <label className="form-label" htmlFor="reset-phone">Số điện thoại</label>
          <input id="reset-phone" className="form-input" type="tel" maxLength={15} required
            value={soDienThoai} onChange={(event) => setSoDienThoai(event.target.value)} />
          <label className="form-label" htmlFor="reset-reason">Lý do</label>
          <textarea id="reset-reason" className="form-input" maxLength={500} required
            value={lyDo} onChange={(event) => setLyDo(event.target.value)} rows={4} />
          <button className="login-btn" type="submit" disabled={cooldown > 0}>
            {cooldown ? `Gửi lại sau ${cooldown}s` : 'Gửi yêu cầu'}
          </button>
        </form>
        <p className="login-register-text"><Link to="/login">Quay lại đăng nhập</Link></p>
      </div>
    </div>
  );
};

export default ForgotPasswordPage;
