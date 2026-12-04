import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { requestPasswordReset } from '../../services/authService';
import './LoginPage.css';

const MESSAGE = 'Nếu email có trong hệ thống, bạn sẽ nhận được thư hướng dẫn trong vài phút.';

const ForgotPasswordPage = () => {
  const [email, setEmail] = useState('');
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
    setMessage(MESSAGE);
    setCooldown(60);
    try {
      await requestPasswordReset(email.trim());
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="login-page">
      <div className="login-card">
        <h1 className="login-title">Quên mật khẩu</h1>
        <p className="login-subtitle">Nhập email để nhận hướng dẫn đặt lại mật khẩu.</p>
        {message && <p role="status">{message}</p>}
        {error && <p className="login-alert login-alert-error" role="alert">{error}</p>}
        <form className="login-form" onSubmit={submit}>
          <label className="form-label" htmlFor="reset-email">Email</label>
          <input id="reset-email" className="form-input" type="email" required
            value={email} onChange={(event) => setEmail(event.target.value)} />
          <button className="login-btn" type="submit" disabled={cooldown > 0}>
            {cooldown ? `Gửi lại sau ${cooldown}s` : 'Gửi email đặt lại'}
          </button>
        </form>
        <p className="login-register-text"><Link to="/login">Quay lại đăng nhập</Link></p>
      </div>
    </div>
  );
};

export default ForgotPasswordPage;
