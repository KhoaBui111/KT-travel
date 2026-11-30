import React, { useState } from 'react';
import { useNavigate, useLocation, Navigate } from 'react-router-dom';
import Header from '../common/Header';
import Stepper from '../common/Stepper';
import { buildBookingPayload, quoteBooking } from '../../services/bookingService';
import './CustomerInfoPage.css';

/**
 * CustomerInfoPage - Trang điền thông tin khách hàng (Bước 2)
 * - Thông tin người liên hệ: họ tên, giới tính, SĐT, email
 * - Danh sách hành khách: họ tên, ngày sinh, giới tính (backend dùng ngày sinh để xếp nhóm tuổi)
 * Bấm "Xác nhận thông tin" -> gọi API báo giá (/api/bookings/quote/) -> sang bước Xác nhận
 */

// Tạo sẵn các dòng hành khách theo số người lớn / trẻ em / em bé đã chọn ở trang chi tiết tour
const taoHanhKhach = (adults, children, infants) => {
  const ds = [];
  const them = (loai, soLuong, goiY) => {
    for (let i = 1; i <= soLuong; i++) {
      ds.push({ label: `${loai} ${i}`, hint: goiY, fullName: '', birthDate: '', gender: 'Nam' });
    }
  };
  them('Người lớn', adults, 'từ 12 tuổi');
  them('Trẻ em', children, '2 – 11 tuổi');
  them('Em bé', infants, 'dưới 2 tuổi');
  return ds;
};

const CustomerInfoPage = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const bookingState = location.state || {};

  // State quản lý form người liên hệ
  const [formData, setFormData] = useState({
    fullName: localStorage.getItem('userName') || '',
    gender: 'Nam',
    phone: '',
    email: localStorage.getItem('userEmail') || '',
    nationality: 'Việt Nam'
  });
  const [passengers, setPassengers] = useState(() =>
    taoHanhKhach(bookingState.adults || 1, bookingState.children || 0, bookingState.infants || 0)
  );
  const [loading, setLoading] = useState(false);

  // Vào thẳng URL mà không qua trang chi tiết tour -> quay về trang chủ
  if (!bookingState.departure) return <Navigate to="/" replace />;

  // Xử lý thay đổi input người liên hệ
  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({ ...prev, [name]: value }));
  };

  // Xử lý thay đổi thông tin 1 hành khách
  const handlePassengerChange = (index, field, value) => {
    setPassengers(prev => prev.map((p, i) => (i === index ? { ...p, [field]: value } : p)));
  };

  // Hành khách 1 thường chính là người liên hệ -> chép nhanh họ tên + giới tính
  const copyContactToFirst = () => {
    handlePassengerChange(0, 'fullName', formData.fullName);
    handlePassengerChange(0, 'gender', formData.gender);
  };

  // Xử lý submit form: hỏi backend báo giá trước khi sang bước xác nhận
  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const quote = await quoteBooking(
        buildBookingPayload({ departureId: bookingState.departure.id, passengers })
      );
      if (!quote.du_cho) {
        alert(`Ngày này chỉ còn ${quote.con_cho} chỗ, không đủ cho ${quote.so_cho_can} khách.`);
        return;
      }
      navigate('/booking/confirm', {
        state: { ...bookingState, customerInfo: formData, passengers, quote }
      });
    } catch (err) {
      alert(err.message); // vd: "Mỗi đơn cần ít nhất 1 người lớn (từ 12 tuổi)."
    } finally {
      setLoading(false);
    }
  };

  // Xử lý hủy - quay lại trang trước
  const handleCancel = () => {
    navigate(-1);
  };

  const today = new Date().toISOString().slice(0, 10);

  return (
    <div className="customer-info-page">
      <Header isLoggedIn={true} />
      <Stepper currentStep={2} />

      <div className="customer-info-container">
        {/* Heading */}
        <div className="customer-info-heading">
          <h2>Thông tin khách hàng</h2>
        </div>

        {/* Form điền thông tin */}
        <form className="customer-info-form" onSubmit={handleSubmit}>
          <h3 className="section-title">Người liên hệ</h3>

          {/* Họ tên */}
          <div className="form-group">
            <label htmlFor="fullName">Họ tên</label>
            <input
              type="text"
              id="fullName"
              name="fullName"
              value={formData.fullName}
              onChange={handleChange}
              placeholder="Nhập họ và tên"
              required
            />
          </div>

          {/* Giới tính */}
          <div className="form-group">
            <label>Giới tính</label>
            <div className="radio-group">
              {['Nam', 'Nữ'].map((g) => (
                <label className="radio-label" key={g}>
                  <input
                    type="radio"
                    name="gender"
                    value={g}
                    checked={formData.gender === g}
                    onChange={handleChange}
                  />
                  <span className="radio-custom"></span>
                  {g}
                </label>
              ))}
            </div>
          </div>

          {/* Số điện thoại */}
          <div className="form-group">
            <label htmlFor="phone">Số điện thoại</label>
            <input
              type="text"
              id="phone"
              name="phone"
              value={formData.phone}
              onChange={handleChange}
              placeholder="VD: 0909123456"
              pattern="0[0-9 .\-]{9,13}"
              title="Số điện thoại 10–11 chữ số, bắt đầu bằng 0"
              required
            />
          </div>

          {/* Email */}
          <div className="form-group">
            <label htmlFor="email">Email</label>
            <input
              type="email"
              id="email"
              name="email"
              value={formData.email}
              onChange={handleChange}
              placeholder="Nhập email"
              required
            />
          </div>

          {/* Quốc tịch */}
          <div className="form-group">
            <label htmlFor="nationality">Quốc tịch</label>
            <input
              type="text"
              id="nationality"
              name="nationality"
              value={formData.nationality}
              onChange={handleChange}
              placeholder="Nhập quốc tịch"
            />
          </div>

          {/* Danh sách hành khách */}
          <h3 className="section-title">
            Danh sách hành khách ({passengers.length})
            <button type="button" className="link-btn" onClick={copyContactToFirst}>
              Hành khách 1 là người liên hệ
            </button>
          </h3>
          <p className="section-hint">
            Ngày sinh dùng để tính giá theo độ tuổi tại ngày khởi hành
            ({bookingState.selectedDate}).
          </p>

          {passengers.map((p, index) => (
            <div className="passenger-card" key={p.label}>
              <div className="passenger-title">
                {p.label} <span>({p.hint})</span>
              </div>
              <div className="passenger-row">
                <div className="form-group">
                  <label>Họ tên</label>
                  <input
                    type="text"
                    value={p.fullName}
                    onChange={(e) => handlePassengerChange(index, 'fullName', e.target.value)}
                    placeholder="Họ tên như trên giấy tờ"
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Ngày sinh</label>
                  <input
                    type="date"
                    value={p.birthDate}
                    max={today}
                    onChange={(e) => handlePassengerChange(index, 'birthDate', e.target.value)}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Giới tính</label>
                  <select
                    value={p.gender}
                    onChange={(e) => handlePassengerChange(index, 'gender', e.target.value)}
                  >
                    <option value="Nam">Nam</option>
                    <option value="Nữ">Nữ</option>
                  </select>
                </div>
              </div>
            </div>
          ))}

          {/* Buttons */}
          <div className="form-buttons">
            <button type="button" className="btn-cancel" onClick={handleCancel}>
              Hủy
            </button>
            <button type="submit" className="btn-confirm" disabled={loading}>
              {loading ? 'Đang kiểm tra...' : 'Xác nhận thông tin'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default CustomerInfoPage;
