import React, { useState, useEffect } from 'react';
import { FiX, FiEye, FiEyeOff, FiLock, FiCheckCircle } from 'react-icons/fi';
import { changePassword } from '../../services/authService';
import './ChangePasswordModal.css';

/**
 * ChangePasswordModal - Modal popup đổi mật khẩu cho người dùng và admin
 * Gửi mật khẩu hiện tại + mật khẩu mới lên Backend API (/api/auth/change-password/);
 * backend kiểm tra mật khẩu cũ, độ mạnh mật khẩu mới, rồi băm và lưu vào bảng tai_khoan
 */
const ChangePasswordModal = ({ isOpen, onClose }) => {
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');

  const [showCurrentPassword, setShowCurrentPassword] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [loading, setLoading] = useState(false);

  // Reset form khi đóng/mở modal
  useEffect(() => {
    if (isOpen) {
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      setShowCurrentPassword(false);
      setShowNewPassword(false);
      setShowConfirmPassword(false);
      setError('');
      setSuccess('');
    }
  }, [isOpen]);

  if (!isOpen) return null;

  // Kiểm tra nhanh ở trình duyệt, rồi gửi lên backend để đổi thật
  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    if (!currentPassword || !newPassword || !confirmPassword) {
      setError('Vui lòng nhập đầy đủ tất cả các trường thông tin!');
      return;
    }
    if (newPassword.length < 8) {
      setError('Mật khẩu mới phải có tối thiểu 8 ký tự!');
      return;
    }
    if (newPassword === currentPassword) {
      setError('Mật khẩu mới không được trùng với mật khẩu hiện tại!');
      return;
    }
    if (newPassword !== confirmPassword) {
      setError('Mật khẩu mới và xác nhận mật khẩu không khớp!');
      return;
    }

    setLoading(true);
    try {
      // Backend kiểm tra mật khẩu hiện tại + độ mạnh mật khẩu mới, rồi băm và lưu
      await changePassword(currentPassword, newPassword);
      setSuccess('Đổi mật khẩu thành công! Lần đăng nhập sau hãy dùng mật khẩu mới.');
      setTimeout(() => onClose(), 1500);
    } catch (err) {
      setError(err.message); // vd: "Mật khẩu hiện tại không chính xác."
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="change-password-backdrop" onClick={onClose}>
      <div 
        className="change-password-modal" 
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-labelledby="modal-title"
      >
        {/* Header Modal */}
        <div className="change-password-header">
          <div className="change-password-title-wrap">
            <div className="change-password-icon-badge">
              <FiLock size={20} />
            </div>
            <div>
              <h2 id="modal-title" className="change-password-title">Đổi Mật Khẩu</h2>
              <p className="change-password-subtitle">
                Nhập mật khẩu hiện tại và mật khẩu mới để cập nhật tài khoản của bạn
              </p>
            </div>
          </div>
          <button 
            type="button" 
            className="change-password-close-btn" 
            onClick={onClose}
            aria-label="Đóng"
          >
            <FiX size={20} />
          </button>
        </div>

        {/* Thông báo lỗi / thành công */}
        {error && <div className="change-password-alert error">{error}</div>}
        {success && (
          <div className="change-password-alert success">
            <FiCheckCircle size={16} /> {success}
          </div>
        )}

        {/* Form Đổi mật khẩu */}
        <form onSubmit={handleSubmit} className="change-password-form">
          {/* Mật khẩu hiện tại */}
          <div className="change-password-field">
            <label className="change-password-label" htmlFor="currentPassword">
              Mật khẩu hiện tại <span className="required-star">*</span>
            </label>
            <div className="change-password-input-wrap">
              <input
                id="currentPassword"
                type={showCurrentPassword ? 'text' : 'password'}
                placeholder="Nhập mật khẩu hiện tại"
                className="change-password-input"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                autoComplete="current-password"
                required
              />
              <button
                type="button"
                className="password-toggle-btn"
                onClick={() => setShowCurrentPassword(!showCurrentPassword)}
                title={showCurrentPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
              >
                {showCurrentPassword ? <FiEyeOff size={18} /> : <FiEye size={18} />}
              </button>
            </div>
          </div>

          {/* Mật khẩu mới */}
          <div className="change-password-field">
            <label className="change-password-label" htmlFor="newPassword">
              Mật khẩu mới <span className="required-star">*</span>
            </label>
            <div className="change-password-input-wrap">
              <input
                id="newPassword"
                type={showNewPassword ? 'text' : 'password'}
                placeholder="Tối thiểu 8 ký tự, có chữ và số"
                className="change-password-input"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                autoComplete="new-password"
                required
              />
              <button
                type="button"
                className="password-toggle-btn"
                onClick={() => setShowNewPassword(!showNewPassword)}
                title={showNewPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
              >
                {showNewPassword ? <FiEyeOff size={18} /> : <FiEye size={18} />}
              </button>
            </div>
          </div>

          {/* Xác nhận mật khẩu mới */}
          <div className="change-password-field">
            <label className="change-password-label" htmlFor="confirmPassword">
              Xác nhận mật khẩu mới <span className="required-star">*</span>
            </label>
            <div className="change-password-input-wrap">
              <input
                id="confirmPassword"
                type={showConfirmPassword ? 'text' : 'password'}
                placeholder="Nhập lại mật khẩu mới"
                className="change-password-input"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                autoComplete="new-password"
                required
              />
              <button
                type="button"
                className="password-toggle-btn"
                onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                title={showConfirmPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
              >
                {showConfirmPassword ? <FiEyeOff size={18} /> : <FiEye size={18} />}
              </button>
            </div>
          </div>

          {/* Hàng nút hành động */}
          <div className="change-password-actions">
            <button
              type="button"
              className="change-password-btn cancel-btn"
              onClick={onClose}
            >
              Hủy
            </button>
            <button
              type="submit"
              className="change-password-btn submit-btn"
              disabled={loading}
            >
              {loading ? 'Đang cập nhật...' : 'Cập nhật mật khẩu'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default ChangePasswordModal;
