import React from 'react';
import { useNavigate, useLocation, Navigate } from 'react-router-dom';
import { FiArrowLeft } from 'react-icons/fi';
import Header from '../common/Header';
import Stepper from '../common/Stepper';
import { formatCurrency } from '../../data/mockData';
import './ConfirmTourPage.css';

/**
 * ConfirmTourPage - Trang xác nhận thông tin tour trước khi thanh toán (Bước 3)
 * Hiển thị người liên hệ + tour + từng hành khách với nhóm tuổi và đơn giá
 * (số liệu lấy từ API báo giá của backend, không tự tính ở trình duyệt)
 */
const ConfirmTourPage = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const bookingState = location.state || {};
  const { tour, customerInfo: customer, quote } = bookingState;

  // Vào thẳng URL mà chưa qua các bước trước -> quay về trang chủ
  if (!quote || !customer) return <Navigate to="/" replace />;

  const soKhach = [
    quote.so_nguoi_lon && `${quote.so_nguoi_lon} người lớn`,
    quote.so_tre_em && `${quote.so_tre_em} trẻ em`,
    quote.so_em_be && `${quote.so_em_be} em bé`
  ].filter(Boolean).join(', ');

  // Xử lý xác nhận -> sang bước chọn phương thức thanh toán
  const handleConfirmPayment = () => {
    navigate('/booking/payment', { state: bookingState });
  };

  // Xử lý hủy -> về trang chi tiết tour
  const handleCancel = () => {
    navigate(tour ? `/tour/${tour.id}` : '/');
  };

  // Xử lý trở về chỉnh sửa
  const handleGoBack = () => {
    navigate(-1);
  };

  const rows = [
    ['Người liên hệ', customer.fullName],
    ['SĐT', customer.phone],
    ['Email', customer.email],
    ['Tên tour', quote.ten_tour],
    ['Ngày khởi hành', bookingState.selectedDate],
    ['Thời lượng', tour?.duration],
    ['Phương tiện', tour?.airline],
    ['Số khách', soKhach],
    ['Số chỗ giữ', `${quote.so_cho_can} (em bé không chiếm chỗ)`]
  ];

  return (
    <div className="confirm-tour-page">
      <Header isLoggedIn={true} />
      <Stepper currentStep={3} />

      <div className="confirm-tour-container">
        {/* Heading */}
        <div className="confirm-tour-heading">
          <h2>Thông tin tour</h2>
        </div>

        {/* Nội dung xác nhận */}
        <div className="confirm-tour-content">
          {/* Link trở về */}
          <button className="confirm-back-link" onClick={handleGoBack}>
            <FiArrowLeft size={18} />
            <span>Trở về chỉnh sửa</span>
          </button>

          {/* Bảng thông tin */}
          <div className="confirm-info-box">
            {rows.map(([label, value]) => (
              <div className="confirm-info-row" key={label}>
                <span className="confirm-info-label">{label}</span>
                <span className="confirm-info-value">{value || '—'}</span>
              </div>
            ))}
          </div>

          {/* Chi tiết giá từng hành khách */}
          <div className="confirm-info-box">
            {quote.chi_tiet.map((hk, index) => (
              <div className="confirm-info-row" key={index}>
                <span className="confirm-info-label">
                  {hk.ho_ten} · {hk.nhom} ({hk.tuoi} tuổi)
                </span>
                <span className="confirm-info-value">
                  {hk.don_gia > 0 ? formatCurrency(hk.don_gia) : 'Miễn phí'}
                </span>
              </div>
            ))}
            <div className="confirm-info-row highlight">
              <span className="confirm-info-label">Tổng tiền</span>
              <span className="confirm-info-value price">{formatCurrency(quote.tong_tien)}</span>
            </div>
          </div>

          {/* Buttons */}
          <div className="confirm-buttons">
            <button className="btn-cancel" onClick={handleCancel}>
              Hủy
            </button>
            <button className="btn-confirm-payment" onClick={handleConfirmPayment}>
              Chọn cách thanh toán
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ConfirmTourPage;
