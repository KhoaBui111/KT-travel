import React, { useEffect, useState } from 'react';
import { FiX, FiAlertTriangle } from 'react-icons/fi';
import { deleteMyAccount } from '../../services/authService';
import { notify } from './feedback';
import './ChangePasswordModal.css'; // dùng chung khung hộp thoại với "Đổi mật khẩu"

/**
 * DeleteAccountModal - Khách tự huỷ tài khoản (DELETE /api/auth/me/)
 *  - Xác nhận bằng mật khẩu (tài khoản tạo bằng Google chưa có mật khẩu -> nhập email)
 *  - Còn đơn chờ thanh toán / sắp đi -> backend từ chối, hiện lý do
 *  - Thành công -> đăng xuất, về trang chủ
 */
const DeleteAccountModal = ({ isOpen, onClose, onDeleted }) => {
  const [xacNhan, setXacNhan] = useState('');
  const [dongY, setDongY] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (isOpen) {
      setXacNhan('');
      setDongY(false);
      setError('');
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const { detail } = await deleteMyAccount(xacNhan);
      notify.success(detail);
      onDeleted();
    } catch (err) {
      setError(err.message); // vd: "Bạn còn 1 đơn đang chờ thanh toán..."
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
        aria-labelledby="delete-account-title"
      >
        <div className="change-password-header">
          <div className="change-password-title-wrap">
            <div className="change-password-icon-badge" style={{ background: '#FDECEA', color: '#e53935' }}>
              <FiAlertTriangle size={20} />
            </div>
            <div>
              <h2 id="delete-account-title" className="change-password-title">Huỷ tài khoản</h2>
              <p className="change-password-subtitle">Thao tác này không thể hoàn tác.</p>
            </div>
          </div>
          <button type="button" className="change-password-close-btn" onClick={onClose} aria-label="Đóng">
            <FiX size={20} />
          </button>
        </div>

        <ul style={{ margin: '0 0 12px', paddingLeft: 20, lineHeight: 1.6, fontSize: '0.92rem' }}>
          <li>Bạn sẽ bị đăng xuất và <strong>không đăng nhập lại được</strong> bằng tài khoản này.</li>
          <li>Họ tên, email, số điện thoại trong tài khoản sẽ bị xoá.</li>
          <li>Phải <strong>huỷ hết các đơn đang chờ thanh toán / chưa đi</strong> trước.</li>
          <li>Đơn đã đi xong hoặc đã huỷ được giữ lại (ẩn danh) để đối soát thanh toán.</li>
        </ul>

        {error && <div className="change-password-alert error">{error}</div>}

        <form onSubmit={handleSubmit} className="change-password-form">
          <div className="change-password-field">
            <label className="change-password-label" htmlFor="xacNhanHuy">
              Mật khẩu <span className="required-star">*</span>
            </label>
            <div className="change-password-input-wrap">
              <input
                id="xacNhanHuy"
                type="password"
                className="change-password-input"
                placeholder="Nhập mật khẩu để xác nhận"
                value={xacNhan}
                onChange={(e) => setXacNhan(e.target.value)}
                autoComplete="current-password"
                required
              />
            </div>
            <small style={{ color: '#888' }}>
              Tài khoản tạo bằng Google (chưa đặt mật khẩu)? Nhập <strong>email</strong> của bạn thay cho mật khẩu.
            </small>
          </div>

          <label style={{ display: 'flex', gap: 8, alignItems: 'flex-start', fontSize: '0.92rem' }}>
            <input type="checkbox" checked={dongY} onChange={(e) => setDongY(e.target.checked)} />
            Tôi hiểu và muốn huỷ tài khoản vĩnh viễn.
          </label>

          <div className="change-password-actions">
            <button type="button" className="change-password-btn cancel-btn" onClick={onClose}>
              Không huỷ nữa
            </button>
            <button
              type="submit"
              className="change-password-btn submit-btn"
              style={{ background: dongY ? '#e53935' : undefined }}
              disabled={loading || !dongY}
            >
              {loading ? 'Đang xử lý...' : 'Huỷ tài khoản'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default DeleteAccountModal;
