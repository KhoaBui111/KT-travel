import React, { useEffect, useRef } from 'react';
import { useNavigate, useLocation, Navigate } from 'react-router-dom';
import { FiCheckCircle } from 'react-icons/fi';
import Header from '../common/Header';
import Stepper from '../common/Stepper';
import { formatCurrency } from '../../data/mockData';
import { getStoredNotifications } from '../common/NotificationDropdown';
import './CompletionPage.css';

/**
 * CompletionPage - Trang báo đặt tour thành công (Bước 4)
 * Hiển thị đơn vừa được backend tạo (mã đơn, trạng thái, hạn giữ chỗ)
 * và đẩy 1 thông báo vào Notification Center
 */

const TEN_PHUONG_THUC = {
  VNPAY: 'VNPay',
  CHUYEN_KHOAN: 'Chuyển khoản ngân hàng',
  VAN_PHONG: 'Thanh toán tại văn phòng'
};

const TEN_TRANG_THAI = {
  CHO_THANH_TOAN: 'Chờ thanh toán',
  DA_XAC_NHAN: 'Đã xác nhận',
  HOAN_THANH: 'Hoàn thành',
  DA_HUY: 'Đã huỷ'
};

const dinhDangNgay = (iso) => new Date(iso).toLocaleDateString('vi-VN');
const dinhDangGio = (iso) =>
  new Date(iso).toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit', year: 'numeric' });

const CompletionPage = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const booking = location.state?.booking;
  const hasNotified = useRef(false);

  // Đẩy thông báo đặt tour thành công vào Notification Center (1 lần)
  useEffect(() => {
    if (!booking || hasNotified.current) return;
    hasNotified.current = true;
    try {
      const newNotif = {
        id: Date.now(),
        type: 'booking',
        title: 'Đặt tour thành công!',
        content: `Đơn #${booking.id} - "${booking.ten_tour}" đang chờ thanh toán trước ${dinhDangGio(booking.han_giu_cho)}.`,
        time: 'Vừa xong',
        isRead: false,
        link: '/history'
      };
      localStorage.setItem('userNotifications', JSON.stringify([newNotif, ...getStoredNotifications()]));
      window.dispatchEvent(new Event('notificationChange'));
    } catch (err) {
      console.error('Lỗi khi thêm thông báo mới:', err);
    }
  }, [booking]);

  if (!booking) return <Navigate to="/" replace />;

  const rows = [
    ['Mã đơn', `#${booking.id}`],
    ['Khách hàng', booking.ho_ten_lien_he],
    ['Ngày đặt', dinhDangNgay(booking.ngay_dat)],
    ['Tour', booking.ten_tour],
    ['Ngày khởi hành', dinhDangNgay(booking.ngay_khoi_hanh)],
    ['Số khách', `${booking.hanh_khach.length} (${booking.so_nguoi_lon} người lớn, ${booking.so_tre_em} trẻ em, ${booking.so_em_be} em bé)`],
    ['Thanh toán', TEN_PHUONG_THUC[booking.phuong_thuc_tt]],
    ['Trạng thái', TEN_TRANG_THAI[booking.trang_thai]],
    ['Giữ chỗ đến', dinhDangGio(booking.han_giu_cho)]
  ];

  return (
    <div className="completion-page">
      <Header isLoggedIn={true} />
      <Stepper currentStep={4} />

      <div className="completion-container">
        {/* Icon check xanh lớn */}
        <div className="completion-icon">
          <FiCheckCircle />
        </div>

        {/* Heading thành công */}
        <h2 className="completion-title">ĐẶT TOUR THÀNH CÔNG</h2>
        <p style={{ textAlign: 'center', marginTop: 0 }}>
          Chỗ của bạn đã được giữ. Vui lòng thanh toán trước thời hạn bên dưới để xác nhận đơn.
        </p>

        {/* Thông tin đơn */}
        <div className="completion-info-box">
          {rows.map(([label, value]) => (
            <div className="completion-info-row" key={label}>
              <span className="completion-info-label">{label}</span>
              <span className="completion-info-value">{value}</span>
            </div>
          ))}
          <div className="completion-info-row">
            <span className="completion-info-label">Tổng thanh toán</span>
            <span className="completion-info-value total-amount">
              {formatCurrency(booking.tong_tien)}
            </span>
          </div>
        </div>

        {/* Button về trang chủ */}
        <button className="btn-go-home" onClick={() => navigate('/')}>
          Về trang chủ
        </button>
      </div>
    </div>
  );
};

export default CompletionPage;
