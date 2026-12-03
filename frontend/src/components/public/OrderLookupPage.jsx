import React, { useState } from 'react';
import { FiSearch, FiAlertCircle } from 'react-icons/fi';
import Header from '../common/Header';
import { lookupBooking } from '../../services/bookingService';
import ElectronicTicket from './ElectronicTicket';
import './OrderLookupPage.css';

/**
 * OrderLookupPage (/tra-cuu-don)
 * Cho phép khách tra cứu vé điện tử bằng Mã đơn + Số điện thoại liên hệ (không cần đăng nhập).
 */
const OrderLookupPage = () => {
  const [maDon, setMaDon] = useState('');
  const [soDienThoai, setSoDienThoai] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [booking, setBooking] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    const cleanedId = String(maDon).replace(/^#/, '').trim();
    const parsedId = Number(cleanedId);
    const phone = soDienThoai.trim();

    if (!cleanedId || !Number.isInteger(parsedId) || parsedId <= 0) {
      setError('Vui lòng nhập mã đơn hợp lệ (chỉ gồm chữ số, ví dụ: 41).');
      return;
    }
    if (!phone) {
      setError('Vui lòng nhập số điện thoại liên hệ.');
      return;
    }

    setLoading(true);
    setError('');
    try {
      const data = await lookupBooking(parsedId, phone);
      setBooking(data);
    } catch (err) {
      setBooking(null);
      setError(err.message || 'Không tìm thấy đơn phù hợp.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="order-lookup-page">
      <Header />

      <div className="container lookup-container">
        <div className="lookup-form-card no-print">
          <h1 className="lookup-title">Tra cứu đơn đặt tour</h1>
          <p className="lookup-subtitle">
            Nhập mã đơn và số điện thoại liên hệ khi đặt tour để xem vé điện tử (không cần đăng nhập).
          </p>

          <form className="lookup-form" onSubmit={handleSubmit}>
            <div className="lookup-field">
              <label htmlFor="lookup-ma-don">Mã đơn</label>
              <input
                id="lookup-ma-don"
                type="text"
                inputMode="numeric"
                placeholder="Ví dụ: 41"
                value={maDon}
                onChange={(e) => setMaDon(e.target.value)}
              />
            </div>

            <div className="lookup-field">
              <label htmlFor="lookup-sdt">Số điện thoại liên hệ</label>
              <input
                id="lookup-sdt"
                type="tel"
                placeholder="Ví dụ: 0909 123 456"
                value={soDienThoai}
                onChange={(e) => setSoDienThoai(e.target.value)}
              />
            </div>

            <button type="submit" className="lookup-submit-btn" disabled={loading}>
              <FiSearch size={17} />
              <span>{loading ? 'Đang tra cứu...' : 'Tra cứu vé'}</span>
            </button>
          </form>

          {error && (
            <div className="lookup-error" role="alert">
              <FiAlertCircle size={17} />
              <span>{error}</span>
            </div>
          )}
        </div>

        {booking && (
          <div className="lookup-result">
            <ElectronicTicket booking={booking} />
          </div>
        )}
      </div>
    </div>
  );
};

export default OrderLookupPage;
