import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  FiSearch, FiBell, FiChevronDown, FiShoppingCart, FiKey, FiLogOut, FiShield, FiUserX, FiHeart,
} from 'react-icons/fi';
import { FaUserCircle } from 'react-icons/fa';
import { getTourMenu } from '../../services/tourService';
import { xoaPhienDangNhap } from '../../services/session';
import NotificationDropdown from './NotificationDropdown';
import { layThongBao, SU_KIEN_THONG_BAO } from '../../services/notificationService';
import ChangePasswordModal from './ChangePasswordModal';
import DeleteAccountModal from './DeleteAccountModal';
import logoImg from '../../assets/logo.png';
import './Header.css';

/**
 * Header Component - Thanh điều hướng chính
 * Quản lý trạng thái đăng nhập, menu danh mục, thanh tìm kiếm
 * Phân quyền hiển thị Menu Admin/User và gắn badge vai trò
 * Tích hợp Notification Center thông báo theo thời gian thực
 */
const Header = ({ isLoggedIn, onLogout }) => {
  const navigate = useNavigate();
  const [loggedIn, setLoggedIn] = useState(
    isLoggedIn !== undefined ? (isLoggedIn || localStorage.getItem('isLoggedIn') === 'true') : (localStorage.getItem('isLoggedIn') === 'true')
  );
  const [userName, setUserName] = useState(localStorage.getItem('userName') || '');
  const [userRole, setUserRole] = useState(localStorage.getItem('userRole') || '');
  const [usingTemporaryPassword, setUsingTemporaryPassword] = useState(
    localStorage.getItem('dungMkTam') === 'true'
  );
  const [activeDrop, setActiveDrop] = useState(null); // 'domestic' | 'international' | 'user' | 'notifications' | null
  const [showSearch, setShowSearch] = useState(false);
  const [searchKeyword, setSearchKeyword] = useState('');
  const [notifications, setNotifications] = useState([]);
  const [notifLoading, setNotifLoading] = useState(false);
  const unreadCount = notifications.filter((n) => !n.isRead).length;
  const [tourMenu, setTourMenu] = useState(null); // { domestic: [điểm đến], international: [quốc gia] }
  const [showChangePassword, setShowChangePassword] = useState(false);
  const [showDeleteAccount, setShowDeleteAccount] = useState(false);

  // Tải thông báo từ đơn đặt tour thật (chưa đăng nhập -> danh sách rỗng)
  const loadNotifications = () => {
    if (localStorage.getItem('isLoggedIn') !== 'true') {
      setNotifications([]);
      return;
    }
    setNotifLoading(true);
    layThongBao()
      .then(setNotifications)
      .catch(() => setNotifications([]))
      .finally(() => setNotifLoading(false));
  };

  // Lắng nghe sự kiện authChange, storage và notificationChange để đồng bộ
  useEffect(() => {
    const updateAuth = () => {
      setLoggedIn(localStorage.getItem('isLoggedIn') === 'true');
      setUserName(localStorage.getItem('userName') || '');
      setUserRole(localStorage.getItem('userRole') || '');
      setUsingTemporaryPassword(localStorage.getItem('dungMkTam') === 'true');
    };

    const onAuth = () => { updateAuth(); loadNotifications(); };
    loadNotifications();

    window.addEventListener('authChange', onAuth);
    window.addEventListener('storage', updateAuth);
    window.addEventListener(SU_KIEN_THONG_BAO, loadNotifications);

    return () => {
      window.removeEventListener('authChange', onAuth);
      window.removeEventListener('storage', updateAuth);
      window.removeEventListener(SU_KIEN_THONG_BAO, loadNotifications);
    };
  }, []);

  // Cập nhật khi prop isLoggedIn thay đổi
  useEffect(() => {
    if (isLoggedIn !== undefined) {
      setLoggedIn(isLoggedIn || localStorage.getItem('isLoggedIn') === 'true');
      setUserName(localStorage.getItem('userName') || '');
      setUserRole(localStorage.getItem('userRole') || '');
    }
  }, [isLoggedIn]);

  // Toggle dropdown menu
  const toggleDropdown = (menu) => {
    setActiveDrop(activeDrop === menu ? null : menu);
  };

  // Đóng tất cả dropdown khi click ra ngoài
  const closeAll = () => {
    setActiveDrop(null);
    setShowSearch(false);
  };

  // Xử lý đăng xuất
  const handleLogout = () => {
    closeAll();
    xoaPhienDangNhap();
    setLoggedIn(false);
    setUserName('');
    setUserRole('');
    if (onLogout) onLogout();
    navigate('/', { replace: true });
  };

  // Xử lý submit tìm kiếm
  const handleSearchSubmit = (e) => {
    e.preventDefault();
    if (searchKeyword.trim()) {
      navigate('/search?q=' + encodeURIComponent(searchKeyword.trim()));
    } else {
      navigate('/search');
    }
    setShowSearch(false);
    setSearchKeyword('');
  };

  // Menu tour: lấy từ tour đang bán (chỉ tải khi mở menu lần đầu)
  const openTourMenu = (loai) => {
    if (!tourMenu) {
      getTourMenu()
        .then(setTourMenu)
        .catch(() => setTourMenu({ domestic: [], international: [] }));
    }
    toggleDropdown(loai);
  };

  const renderTourMenu = (loai) => {
    const laTrongNuoc = loai === 'domestic';
    const ds = tourMenu ? tourMenu[loai] : null;
    return (
      <div className="dropdown-menu">
        <div className="dropdown-section">
          <h4 className="dropdown-heading">{laTrongNuoc ? 'Điểm đến' : 'Quốc gia'}</h4>
          <ul className="dropdown-list">
            <li>
              <Link
                to={`/search?loai=${laTrongNuoc ? 'trong-nuoc' : 'ngoai-nuoc'}`}
                className="dropdown-link"
                onClick={closeAll}
              >
                <strong>Tất cả tour {laTrongNuoc ? 'trong nước' : 'ngoài nước'}</strong>
              </Link>
            </li>
            {!ds && <li className="dropdown-link">Đang tải...</li>}
            {ds && ds.length === 0 && <li className="dropdown-link">Chưa có tour</li>}
            {ds && ds.map((ten) => (
              <li key={ten}>
                <Link
                  to={`/search?q=${encodeURIComponent(ten)}`}
                  className="dropdown-link"
                  onClick={closeAll}
                >
                  {ten}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </div>
    );
  };

  return (
    <>
      {loggedIn && usingTemporaryPassword && (
        <div className="temporary-password-banner" role="status">
          <span>Bạn đang dùng mật khẩu do quản trị viên cấp. Nên đổi mật khẩu mới.</span>
          <button type="button" onClick={() => setShowChangePassword(true)}>
            Đổi mật khẩu
          </button>
        </div>
      )}
      {/* Overlay để đóng dropdown khi click ra ngoài */}
      {activeDrop && <div className="header-overlay" onClick={closeAll} />}
      
      <header className="header">
        <div className="header-container">
          {/* Logo */}
          <Link to="/" className="header-logo" onClick={closeAll}>
            <img src={logoImg} alt="KT Travel" className="header-logo-img" />
          </Link>

          {/* Navigation chính */}
          <nav className="header-nav">
            {/* Tour trong nước */}
            <div className="nav-item">
              <button 
                className={`nav-link ${activeDrop === 'domestic' ? 'active' : ''}`}
                onClick={() => openTourMenu('domestic')}
              >
                Tour trong nước <FiChevronDown className="chevron-icon" />
              </button>
              {activeDrop === 'domestic' && renderTourMenu('domestic')}
            </div>

            {/* Tour ngoài nước */}
            <div className="nav-item">
              <button 
                className={`nav-link ${activeDrop === 'international' ? 'active' : ''}`}
                onClick={() => openTourMenu('international')}
              >
                Tour ngoài nước <FiChevronDown className="chevron-icon" />
              </button>
              {activeDrop === 'international' && renderTourMenu('international')}
            </div>

          </nav>

          {/* Phần bên phải */}
          <div className="header-right">
            {/* Search */}
            <button 
              className="icon-btn" 
              onClick={() => setShowSearch(!showSearch)}
              title="Tìm kiếm"
            >
              <FiSearch size={20} />
            </button>

            {loggedIn ? (
              <>
                {/* Bell notification */}
                <div className="nav-item notif-menu">
                  <button 
                    className={`icon-btn notif-btn ${activeDrop === 'notifications' ? 'active' : ''}`} 
                    onClick={() => {
                      if (activeDrop !== 'notifications') loadNotifications(); // mở ra -> tải mới
                      toggleDropdown('notifications');
                    }}
                    title="Thông báo"
                    aria-label="Thông báo"
                  >
                    <FiBell size={20} />
                    {unreadCount > 0 && (
                      <span className="notif-badge">{unreadCount > 9 ? '9+' : unreadCount}</span>
                    )}
                  </button>

                  {activeDrop === 'notifications' && (
                    <NotificationDropdown notifications={notifications} loading={notifLoading} onClose={closeAll} />
                  )}
                </div>

                {/* User avatar */}
                <div className="nav-item user-menu">
                  <button 
                    className="user-avatar-btn"
                    onClick={() => toggleDropdown('user')}
                    title="Tài khoản"
                  >
                    <FaUserCircle size={32} className="user-avatar-icon" />
                  </button>
                  {activeDrop === 'user' && (
                    <div className="dropdown-menu user-dropdown">
                      {/* Tên người dùng & Role Badge */}
                      <div className="user-dropdown-header">
                        <div className="user-dropdown-name">
                          {userName || 'Người dùng'} {userRole === 'admin' && <span className="admin-badge">Admin</span>}
                        </div>
                      </div>

                      {/* Nút vào Trang Quản Trị dành riêng cho Admin */}
                      {userRole === 'admin' && (
                        <Link to="/admin/dashboard" className="dropdown-link user-link admin-nav-link" onClick={closeAll}>
                          <FiShield className="user-link-icon admin-icon" />
                          Trang Quản Trị
                        </Link>
                      )}

                      <Link to="/history" className="dropdown-link user-link" onClick={closeAll}>
                        <FiShoppingCart className="user-link-icon" />
                        Đơn đặt tour
                      </Link>
                      <Link to="/yeu-thich" className="dropdown-link user-link" onClick={closeAll}>
                        <FiHeart className="user-link-icon" />
                        Tour yêu thích
                      </Link>
                      <button 
                        type="button"
                        className="dropdown-link user-link" 
                        onClick={() => {
                          closeAll();
                          setShowChangePassword(true);
                        }}
                      >
                        <FiKey className="user-link-icon" />
                        Đổi mật khẩu
                      </button>
                      {userRole !== 'admin' && (
                        <button
                          type="button"
                          className="dropdown-link user-link"
                          onClick={() => {
                            closeAll();
                            setShowDeleteAccount(true);
                          }}
                        >
                          <FiUserX className="user-link-icon" />
                          Huỷ tài khoản
                        </button>
                      )}
                      <button 
                        type="button"
                        className="dropdown-link user-link logout-link"
                        onClick={handleLogout}
                      >
                        <FiLogOut className="user-link-icon" />
                        Đăng xuất
                      </button>
                    </div>
                  )}
                </div>
              </>
            ) : (
              <>
                <Link to="/login" className="auth-link">Đăng nhập</Link>
                <Link to="/register" className="auth-link auth-register">Đăng ký</Link>
              </>
            )}
          </div>
        </div>

        {/* Search bar (expandable) */}
        {showSearch && (
          <div className="search-bar">
            <div className="header-container">
              <form onSubmit={handleSearchSubmit} style={{ width: '100%' }}>
                <input 
                  type="text" 
                  placeholder="Tìm kiếm tour du lịch... (Nhấn Enter để tìm)" 
                  className="search-input"
                  value={searchKeyword}
                  onChange={(e) => setSearchKeyword(e.target.value)}
                  autoFocus
                />
              </form>
            </div>
          </div>
        )}
        {/* Modal Popup Đổi Mật Khẩu */}
        <ChangePasswordModal 
          isOpen={showChangePassword} 
          onClose={() => setShowChangePassword(false)} 
        />
        {/* Modal Huỷ tài khoản: thành công -> đăng xuất, về trang chủ */}
        <DeleteAccountModal
          isOpen={showDeleteAccount}
          onClose={() => setShowDeleteAccount(false)}
          onDeleted={() => {
            setShowDeleteAccount(false);
            handleLogout();
          }}
        />
      </header>
    </>
  );
};

export default Header;
