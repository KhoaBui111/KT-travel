import React from 'react';
import { useNavigate } from 'react-router-dom';
import { FiCheckCircle, FiClock, FiCheck, FiBell, FiStar, FiXCircle } from 'react-icons/fi';
import { danhDauDaDoc } from '../../services/notificationService';
import './NotificationDropdown.css';

/**
 * NotificationDropdown - Panel thông báo.
 * Danh sách do Header tải từ đơn đặt tour thật (services/notificationService.js)
 * rồi truyền vào qua props: notifications, loading.
 */
const NotificationDropdown = ({ notifications = [], loading = false, onClose }) => {
  const navigate = useNavigate();
  const laAdmin = localStorage.getItem('userRole') === 'admin';

  // Đánh dấu tất cả là đã đọc
  const handleMarkAllAsRead = (e) => {
    e.stopPropagation();
    danhDauDaDoc(notifications.map((n) => n.id));
  };

  // Click vào 1 thông báo -> đánh dấu đã đọc, đóng panel, mở trang liên quan
  const handleItemClick = (item) => {
    if (!item.isRead) danhDauDaDoc([item.id]);
    if (onClose) onClose();
    if (item.link) navigate(item.link);
  };

  // Render Icon theo loại thông báo
  const ICON = {
    pending: ['notif-icon-promo', <FiClock size={18} />],
    booking: ['notif-icon-booking', <FiCheckCircle size={18} />],
    review: ['notif-icon-tour', <FiStar size={18} />],
    cancel: ['notif-icon-default', <FiXCircle size={18} />],
  };
  const renderIcon = (type) => {
    const [cls, icon] = ICON[type] || ICON.booking;
    return <div className={`notif-icon-badge ${cls}`}>{icon}</div>;
  };

  const unreadCount = notifications.filter(n => !n.isRead).length;

  return (
    <div className="notification-dropdown" onClick={(e) => e.stopPropagation()}>
      {/* Header Panel */}
      <div className="notif-dropdown-header">
        <div className="notif-header-title">
          <span>Thông báo</span>
          {unreadCount > 0 && (
            <span className="notif-unread-count-pill">{unreadCount} mới</span>
          )}
        </div>
        <div className="notif-header-actions">
          {unreadCount > 0 && (
            <button 
              className="notif-action-btn"
              onClick={handleMarkAllAsRead}
              title="Đánh dấu tất cả đã đọc"
            >
              <FiCheck className="action-icon" /> Đã đọc tất cả
            </button>
          )}
        </div>
      </div>

      {/* Danh sách thông báo */}
      <div className="notif-list-container">
        {loading && notifications.length === 0 ? (
          <div className="notif-empty-state">
            <p className="notif-empty-text">Đang tải thông báo...</p>
          </div>
        ) : notifications.length === 0 ? (
          <div className="notif-empty-state">
            <div className="notif-empty-icon">
              <FiBell size={42} />
            </div>
            <p className="notif-empty-text">Bạn không có thông báo nào</p>
            <span className="notif-empty-sub">Cập nhật về đơn đặt tour sẽ hiển thị tại đây</span>
          </div>
        ) : (
          <ul className="notif-list">
            {notifications.map((item) => (
              <li
                key={item.id}
                className={`notif-item ${!item.isRead ? 'notif-item-unread' : 'notif-item-read'}`}
                onClick={() => handleItemClick(item)}
              >
                {/* Icon loại thông báo */}
                <div className="notif-item-left">
                  {renderIcon(item.type)}
                </div>

                {/* Nội dung thông báo */}
                <div className="notif-item-center">
                  <div className="notif-item-title-row">
                    <span className="notif-item-title">{item.title}</span>
                  </div>
                  <p className="notif-item-desc">{item.content}</p>
                  <div className="notif-item-meta">
                    <FiClock className="notif-time-icon" size={12} />
                    <span className="notif-item-time">{item.time}</span>
                  </div>
                </div>

                {/* Chấm tròn chưa đọc */}
                {!item.isRead && (
                  <div className="notif-item-right">
                    <span className="notif-unread-dot" title="Chưa đọc" />
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* Footer Panel */}
      {notifications.length > 0 && (
        <div className="notif-dropdown-footer">
          <button 
            type="button" 
            className="notif-footer-link"
            onClick={() => {
              if (onClose) onClose();
              navigate(laAdmin ? '/admin/customer-tours' : '/history');
            }}
          >
            {laAdmin ? 'Xem tất cả đơn đặt tour' : 'Xem lịch sử đơn đặt tour'}
          </button>
        </div>
      )}
    </div>
  );
};

export default NotificationDropdown;
