import React, { useState } from 'react';
import { useNavigate, useLocation, Navigate } from 'react-router-dom';
import Header from '../common/Header';
import Stepper from '../common/Stepper';
import { formatCurrency } from '../../data/mockData';
import {
  buildBookingPayload,
  createBooking,
  startVnpayPayment
} from '../../services/bookingService';
import { notify } from '../common/feedback';
import './PaymentPage.css';

/**
 * PaymentPage - Trang chọn phương thức thanh toán (Bước 3→4)
 * Bấm "Đặt tour" -> POST /api/bookings/ : lưu đơn + hành khách, GIỮ CHỖ trong thời hạn:
 *   VNPay 30 phút · Chuyển khoản 24 giờ · Tại văn phòng 48 giờ (bảng tham_so)
 * Chọn VNPay: đặt xong chuyển luôn sang trang thanh toán VNPay sandbox.
 */

// Mã phương thức khớp với CHECK của cột don_dat_tour.phuong_thuc_tt
const METHODS = [
  {
    value: 'VNPAY',
    title: 'VNPAY',
    desc: 'Thẻ ATM, Visa, MasterCard, QR Code · giữ chỗ 30 phút',
    icon: (
      <svg viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect width="48" height="48" rx="8" fill="#005BAA" />
        <text x="24" y="20" textAnchor="middle" fill="#FFFFFF" fontSize="8" fontWeight="bold">VN</text>
        <text x="24" y="32" textAnchor="middle" fill="#EC1C24" fontSize="8" fontWeight="bold">PAY</text>
      </svg>
    )
  },
  {
    value: 'CHUYEN_KHOAN',
    title: 'Chuyển khoản ngân hàng',
    desc: 'Chuyển khoản theo hướng dẫn gửi qua email · giữ chỗ 24 giờ',
    icon: (
      <svg viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect width="48" height="48" rx="8" fill="#0F9D58" />
        <text x="24" y="29" textAnchor="middle" fill="#FFFFFF" fontSize="9" fontWeight="bold">BANK</text>
      </svg>
    )
  },
  {
    value: 'VAN_PHONG',
    title: 'Thanh toán tại văn phòng',
    desc: 'Đến văn phòng KT Travel thanh toán · giữ chỗ 48 giờ',
    icon: (
      <svg viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect width="48" height="48" rx="8" fill="#F4B400" />
        <text x="24" y="29" textAnchor="middle" fill="#1a2332" fontSize="9" fontWeight="bold">KT</text>
      </svg>
    )
  }
];

const PaymentPage = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const bookingState = location.state || {};
  const [selectedMethod, setSelectedMethod] = useState('VNPAY');
  const [loading, setLoading] = useState(false);

  if (!bookingState.quote || !bookingState.customerInfo) return <Navigate to="/" replace />;

  // Đặt tour: backend kiểm tra lại giá + số chỗ, khoá dòng lịch khởi hành rồi mới giữ chỗ
  const handlePayment = async () => {
    setLoading(true);
    try {
      const booking = await createBooking(
        buildBookingPayload({
          departureId: bookingState.departure.id,
          passengers: bookingState.passengers,
          contact: bookingState.customerInfo,
          paymentMethod: selectedMethod,
          coupon: bookingState.couponCode,
        })
      );
      if (selectedMethod === 'VNPAY') {
        try {
          await startVnpayPayment(booking.id); // rời trang, sang VNPay
          return;
        } catch (err) {
          // Đơn ĐÃ được giữ chỗ, chỉ là chưa mở được VNPay -> báo và cho thanh toán lại sau
          notify.info(`${err.message}\nĐơn #${booking.id} vẫn được giữ chỗ, bạn có thể thanh toán lại trong Lịch sử đặt tour.`);
        }
      }
      navigate('/booking/complete', { state: { booking }, replace: true });
    } catch (err) {
      notify.error(err.message); // vd: "Chỉ còn 1 chỗ, không đủ cho 2 khách." (người khác vừa đặt trước)
    } finally {
      setLoading(false);
    }
  };

  // Xử lý hủy
  const handleCancel = () => {
    navigate(-1);
  };

  return (
    <div className="payment-page">
      <Header isLoggedIn={true} />
      <Stepper currentStep={3} />

      <div className="payment-container">
        {/* Heading */}
        <div className="payment-heading">
          <h2>Phương thức thanh toán</h2>
        </div>

        {/* Nội dung thanh toán */}
        <div className="payment-content">
          <div className="payment-price-summary">
            {bookingState.quote.so_tien_giam > 0 && <>
              <p>Tạm tính: {formatCurrency(bookingState.quote.tong_tien)}</p>
              <p>Giảm: -{formatCurrency(bookingState.quote.so_tien_giam)}</p>
            </>}
            <p className="payment-total">Tổng tiền: <strong>{formatCurrency(
              bookingState.quote.tong_tien_sau_giam ?? bookingState.quote.tong_tien
            )}</strong></p>
          </div>

          {METHODS.map((m) => (
            <div
              key={m.value}
              className={`payment-option ${selectedMethod === m.value ? 'selected' : ''}`}
              onClick={() => setSelectedMethod(m.value)}
            >
              <div className="payment-option-radio">
                <input
                  type="radio"
                  name="paymentMethod"
                  value={m.value}
                  checked={selectedMethod === m.value}
                  onChange={() => setSelectedMethod(m.value)}
                />
                <span className="radio-indicator"></span>
              </div>
              <div className="payment-option-icon">{m.icon}</div>
              <div className="payment-option-info">
                <h3>{m.title}</h3>
                <p>{m.desc}</p>
              </div>
            </div>
          ))}

          {/* Buttons */}
          <div className="payment-buttons">
            <button className="btn-cancel" onClick={handleCancel} disabled={loading}>
              Hủy
            </button>
            <button className="btn-pay" onClick={handlePayment} disabled={loading}>
              {loading ? 'Đang xử lý...' : selectedMethod === 'VNPAY' ? 'Đặt tour & thanh toán' : 'Đặt tour'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default PaymentPage;
