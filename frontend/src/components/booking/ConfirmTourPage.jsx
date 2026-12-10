import React, { useEffect, useState } from 'react';
import { useNavigate, useLocation, Navigate } from 'react-router-dom';
import { FiArrowLeft } from 'react-icons/fi';
import Header from '../common/Header';
import Stepper from '../common/Stepper';
import { formatCurrency } from '../../data/mockData';
import {
  buildBookingPayload, getAvailableCoupons, quoteBooking,
} from '../../services/bookingService';
import { notify } from '../common/feedback';
import CancellationPolicy from '../common/CancellationPolicy';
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
  const [coupon, setCoupon] = useState(bookingState.couponCode || '');
  const [busy, setBusy] = useState(false);
  const [availableCoupons, setAvailableCoupons] = useState([]);

  // Danh sách mã đang dùng được, để khách chọn thay vì phải tự biết mã
  useEffect(() => {
    let active = true;
    getAvailableCoupons()
      .then((list) => { if (active) setAvailableCoupons(Array.isArray(list) ? list : []); })
      .catch(() => { if (active) setAvailableCoupons([]); });
    return () => { active = false; };
  }, []);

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

  const applyCoupon = async (event, code = coupon) => {
    if (event) event.preventDefault();
    const ma = code.trim();
    setCoupon(ma);
    setBusy(true);
    try {
      const nextQuote = await quoteBooking(buildBookingPayload({
        departureId: bookingState.departure.id,
        passengers: bookingState.passengers,
        coupon: ma,
      }));
      navigate('/booking/confirm', { replace: true, state: {
        ...bookingState, quote: nextQuote, couponCode: ma.toUpperCase(),
      } });
      notify.success('Đã áp dụng mã giảm giá.');
    } catch (error) {
      notify.error(error.message);
    } finally {
      setBusy(false);
    }
  };

  const removeCoupon = async () => {
    setCoupon('');
    setBusy(true);
    try {
      const nextQuote = await quoteBooking(buildBookingPayload({
        departureId: bookingState.departure.id,
        passengers: bookingState.passengers,
      }));
      navigate('/booking/confirm', { replace: true, state: {
        ...bookingState, quote: nextQuote, couponCode: '',
      } });
    } catch (error) {
      notify.error(error.message);
    } finally {
      setBusy(false);
    }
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
            {!!quote.so_tien_giam && <>
              <div className="confirm-info-row">
                <span className="confirm-info-label">Tạm tính</span>
                <span className="confirm-info-value">{formatCurrency(quote.tong_tien)}</span>
              </div>
              <div className="confirm-info-row">
                <span className="confirm-info-label">Giảm</span>
                <span className="confirm-info-value">-{formatCurrency(quote.so_tien_giam)}</span>
              </div>
            </>}
            <div className="confirm-info-row highlight">
              <span className="confirm-info-label">Tổng tiền</span>
              <span className="confirm-info-value price">{formatCurrency(
                quote.tong_tien_sau_giam ?? quote.tong_tien
              )}</span>
            </div>
          </div>

          <form className="coupon-apply-form" onSubmit={applyCoupon}>
            <label htmlFor="coupon-code">Mã giảm giá</label>
            <input id="coupon-code" value={coupon}
              onChange={(event) => setCoupon(event.target.value)}
              placeholder="Nhập mã giảm giá"
              disabled={busy || Boolean(bookingState.couponCode)} />
            {bookingState.couponCode ? <button type="button" onClick={removeCoupon} disabled={busy}>
              Gỡ mã</button> : <button type="submit" disabled={busy || !coupon.trim()}>
              {busy ? 'Đang kiểm tra...' : 'Áp dụng'}</button>}
            <small>Mã giảm giá không thể thêm sau khi thanh toán.</small>
          </form>
          {!bookingState.couponCode && (
            <div className="coupon-available">
              <p className="coupon-available-title">
                Mã đang có {availableCoupons.length > 0 && `(${availableCoupons.length})`}
              </p>
              {availableCoupons.length === 0 ? (
                <p className="coupon-available-empty">Hiện chưa có mã giảm giá nào.</p>
              ) : (
                <div className="coupon-available-list">
                  {availableCoupons.map((c) => {
                    const chuaDu = Number(quote.tong_tien) < Number(c.don_toi_thieu);
                    const muc = c.loai === 'PHAN_TRAM'
                      ? `Giảm ${Number(c.gia_tri)}%${c.giam_toi_da ? `, tối đa ${formatCurrency(c.giam_toi_da)}` : ''}`
                      : `Giảm ${formatCurrency(c.gia_tri)}`;
                    const hsd = c.ngay_ket_thuc.split('-').reverse().join('/');
                    return (
                      <button
                        type="button"
                        key={c.ma}
                        className="coupon-chip"
                        disabled={busy || chuaDu}
                        onClick={() => applyCoupon(null, c.ma)}
                        title={chuaDu ? `Cần đơn từ ${formatCurrency(c.don_toi_thieu)}` : 'Bấm để áp dụng'}
                      >
                        <strong>{c.ma}</strong>
                        <span>{muc}</span>
                        <small>
                          {Number(c.don_toi_thieu) > 0 && `Đơn từ ${formatCurrency(c.don_toi_thieu)} · `}
                          HSD {hsd}
                        </small>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          )}
          <CancellationPolicy departureDate={bookingState.departure?.date}
            holiday={bookingState.departure?.holiday} fee={quote.phi_huy_neu_huy_hom_nay} />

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
