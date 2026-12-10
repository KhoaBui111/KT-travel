import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { FiChevronRight, FiMapPin, FiClock, FiCalendar, FiHeart } from 'react-icons/fi';
import { MdFlight } from 'react-icons/md';
import { FaPlus, FaMinus, FaCheckCircle } from 'react-icons/fa';
import Header from '../common/Header';
import { formatCurrency } from '../../data/mockData';
import { getPublicTour, getTourReviews } from '../../services/tourService';
import StarRating from '../common/StarRating';
import { notify } from '../common/feedback';
import TourTripInfo from './TourTripInfo';
import { formatGio } from '../../utils/tripFormatters';
import {
  addFavorite,
  getCancellationPolicy,
  removeFavorite,
} from '../../services/bookingService';
import CancellationPolicy from '../common/CancellationPolicy';
import './TourDetailPage.css';

/**
 * TourDetailPage Component - Trang chi tiết tour
 * Hiển thị gallery, thông tin tour, chọn ngày, số người và đặt tour
 */
const TourDetailPage = () => {
  const { id } = useParams();
  const laQuanTri = localStorage.getItem('userRole') === 'admin';
  const navigate = useNavigate();

  // Lấy tour theo ID từ API
  const [tour, setTour] = useState(null);
  const [reviews, setReviews] = useState(null); // đánh giá của khách đã đi tour
  const [policy, setPolicy] = useState(null);
  const [favorite, setFavorite] = useState(false);

  useEffect(() => {
    getTourReviews(id).then(setReviews).catch(() => setReviews(null));
    getCancellationPolicy().then(setPolicy).catch(() => setPolicy(null));
  }, [id]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    getPublicTour(id)
      .then(setTour)
      .catch(() => setTour(null)) // 404 hoặc lỗi mạng -> coi như không tìm thấy
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(() => {
    setFavorite(Boolean(tour?.is_favorite));
  }, [tour]);

  // State quản lý ảnh gallery đang chọn
  const [selectedImage, setSelectedImage] = useState(0);
  // State ngày khởi hành được chọn
  const [selectedDate, setSelectedDate] = useState(0);
  // State số lượng người
  const [adults, setAdults] = useState(1);
  const [children, setChildren] = useState(0);
  const [infants, setInfants] = useState(0);

  // Đang tải
  if (loading) {
    return (
      <div className="tour-detail-page">
        <Header />
        <div className="container tour-not-found">
          <p>Đang tải tour... (lần đầu có thể mất khoảng 50 giây)</p>
        </div>
      </div>
    );
  }

  // Nếu không tìm thấy tour
  if (!tour) {
    return (
      <div className="tour-detail-page">
        <Header />
        <div className="container tour-not-found">
          <h2>Không tìm thấy tour</h2>
          <Link to="/">Quay lại trang chủ</Link>
        </div>
      </div>
    );
  }

  // Gallery luôn có ít nhất 1 ảnh (toPublicTour đã bù)
  const gallery = tour.gallery;

  // Tính tổng cộng (trẻ em 75%, em bé miễn phí)
  const totalPrice = tour.price * adults + tour.price * 0.75 * children;

  // Hàm tăng/giảm số lượng
  const adjustCount = (setter, current, delta, min = 0) => {
    const next = current + delta;
    if (next >= min) setter(next);
  };

  // Đợt khởi hành đang chọn (từ bảng lich_khoi_hanh) và số chỗ cần (em bé không chiếm chỗ)
  const departure = tour.departures[selectedDate];
  const gioTapTrung = formatGio(departure?.meeting_time);
  const diemTapTrung = departure?.meeting_point?.trim();
  const choCan = adults + children;
  const khongDatDuoc = !departure || departure.seats_left < choCan;
  // Giới hạn giống backend: đủ chỗ trống, tối đa 20 khách/đơn, mỗi em bé đi kèm 1 người lớn
  const SO_KHACH_TOI_DA = 20;
  const conCho = departure ? departure.seats_left : 0;
  const hetChoThem = choCan >= conCho || adults + children + infants >= SO_KHACH_TOI_DA;
  const duEmBe = infants >= adults || adults + children + infants >= SO_KHACH_TOI_DA;
  // Giảm người lớn thì số em bé không được vượt số người lớn còn lại
  const giamNguoiLon = () => {
    if (adults <= 1) return;
    setAdults(adults - 1);
    setInfants((eb) => Math.min(eb, adults - 1));
  };

  // Xử lý đặt tour
  const handleBooking = () => {
    if (!departure) {
      notify.info('Tour này chưa có lịch khởi hành, vui lòng liên hệ để được tư vấn.');
      return;
    }
    if (departure.seats_left < choCan) {
      notify.error(`Ngày này chỉ còn ${departure.seats_left} chỗ, vui lòng giảm số khách hoặc chọn ngày khác.`);
      return;
    }
    if (!localStorage.getItem('authToken')) {
      notify.info('Vui lòng đăng nhập để đặt tour.');
      navigate('/login');
      return;
    }
    navigate('/booking/customer-info', {
      state: {
        tour,
        departure, // { id, date, seats_left, ... } -> id gửi lên API đặt tour
        selectedDate: tour.dates[selectedDate],
        adults,
        children,
        infants,
        quantity: adults + children + infants,
        totalPrice // giá tạm tính; giá chính xác do backend tính ở bước sau
      }
    });
  };

  const toggleFavorite = async () => {
    if (!localStorage.getItem('authToken')) {
      notify.info('Vui lòng đăng nhập để lưu tour yêu thích.');
      navigate('/login');
      return;
    }
    try {
      if (favorite) await removeFavorite(tour.id);
      else await addFavorite(tour.id);
      setFavorite(!favorite);
    } catch (error) {
      notify.error(error.detail || 'Không thể cập nhật tour yêu thích.');
    }
  };

  return (
    <div className="tour-detail-page">
      <Header />

      <div className="container">
        {/* Breadcrumb */}
        <nav className="breadcrumb">
          <Link to="/" className="breadcrumb-link">Trang chủ</Link>
          <FiChevronRight className="breadcrumb-sep" />
          <span className="breadcrumb-current">{tour.name}</span>
        </nav>

        {/* Nội dung chính */}
        <div className="tour-detail-content">
          {/* Cột trái: Gallery ảnh */}
          <div className="tour-gallery">
            <div className="gallery-main">
              <img
                src={gallery[selectedImage]}
                alt={tour.name}
                className="gallery-main-img"
              />
            </div>
            <div className="gallery-thumbs">
              {gallery.map((img, index) => (
                <button
                  key={index}
                  className={`gallery-thumb ${index === selectedImage ? 'active' : ''}`}
                  onClick={() => setSelectedImage(index)}
                >
                  <img src={img} alt={`${tour.name} ${index + 1}`} />
                </button>
              ))}
            </div>
          </div>

          {/* Cột phải: Thông tin tour */}
          <div className="tour-info-panel">
            <div className="tour-title-row"><h1 className="tour-detail-title">{tour.name}</h1>
              <button type="button" className="tour-favorite-button" onClick={toggleFavorite}
                aria-label={favorite ? 'Bỏ yêu thích' : 'Thêm vào yêu thích'}>
                <FiHeart fill={favorite ? 'currentColor' : 'none'} />
              </button></div>
            {tour.review_count > 0 && (
              <p style={{ margin: '4px 0 12px' }}>
                <StarRating value={tour.rating} /> <strong>{tour.rating}</strong>/5
                <span style={{ color: '#888' }}> ({tour.review_count} đánh giá)</span>
              </p>
            )}

            {/* Giá */}
            <div className="tour-price-box">
              <span className="tour-price-value">{formatCurrency(tour.price)}</span>
              <span className="tour-price-unit">/ người</span>
            </div>

            {/* Thông tin cơ bản */}
            <div className="tour-meta">
              <div className="tour-meta-item">
                <FiMapPin className="tour-meta-icon" />
                <span className="tour-meta-label">Khởi hành:</span>
                <span className="tour-meta-value">{tour.departure}</span>
              </div>
              <div className="tour-meta-item">
                <FiClock className="tour-meta-icon" />
                <span className="tour-meta-label">Thời lượng:</span>
                <span className="tour-meta-value">{tour.duration}</span>
              </div>
              <div className="tour-meta-item">
                <MdFlight className="tour-meta-icon" />
                <span className="tour-meta-label">Hãng:</span>
                <span className="tour-meta-value">{tour.airline}</span>
              </div>
            </div>

            {/* Chọn ngày khởi hành */}
            <div className="tour-dates">
              {policy && <CancellationPolicy policy={policy} departureDate={departure?.date}
                holiday={departure?.holiday} />}
              <h3 className="info-label">
                <FiCalendar className="info-label-icon" />
                Ngày khởi hành
              </h3>
              <div className="date-buttons">
                {tour.dates.length === 0 && (
                  <span className="people-note">Liên hệ để chọn ngày khởi hành</span>
                )}
                {tour.dates.map((date, index) => {
                  // Số chỗ còn lại của ngày này (từ bảng lich_khoi_hanh)
                  const conCho = tour.departures[index]?.seats_left;
                  const hetCho = conCho === 0;
                  const leTet = tour.departures[index]?.holiday; // chạm ngày lễ (bảng ngay_le)
                  return (
                    <button
                      key={index}
                      className={`date-btn ${index === selectedDate ? 'active' : ''}`}
                      onClick={() => setSelectedDate(index)}
                      disabled={hetCho}
                      title={hetCho ? 'Đã hết chỗ' : leTet ? 'Đợt khởi hành dịp Lễ, Tết' : undefined}
                    >
                      {leTet && <span className="date-holiday-tag">Lễ Tết</span>}
                      {date}
                      {conCho !== undefined && (
                        <small style={{ display: 'block', fontSize: '0.75em', opacity: 0.8 }}>
                          {hetCho ? 'Hết chỗ' : `Còn ${conCho} chỗ`}
                        </small>
                      )}
                    </button>
                  );
                })}
              </div>
              {departure && (gioTapTrung || diemTapTrung) && (
                <div className="departure-meeting-box">
                  <div className="departure-meeting-title">
                    Thông tin tập trung ({tour.dates[selectedDate]})
                  </div>
                  {gioTapTrung && (
                    <div className="departure-meeting-row">
                      <FiClock size={14} />
                      <span>
                        Giờ tập trung: <strong>{gioTapTrung}</strong>
                      </span>
                    </div>
                  )}
                  {diemTapTrung && (
                    <div className="departure-meeting-row">
                      <FiMapPin size={14} />
                      <span>
                        Điểm tập trung: <strong>{diemTapTrung}</strong>
                      </span>
                    </div>
                  )}
                </div>
              )}
              {departure?.holiday && (
                <p className="holiday-note">
                  🎉 Đợt này rơi vào dịp Lễ, Tết: phí huỷ theo chính sách Lễ, Tết
                  (20% nếu báo trước từ 30 ngày, cao nhất 100%).{' '}
                  <Link to="/thong-tin/dieu-khoan-su-dung">Xem điều khoản</Link>
                </p>
              )}
            </div>

            {laQuanTri ? (
              <div className="admin-preview-box">
                <p className="admin-preview-title">Chế độ xem của quản trị viên</p>
                <p className="admin-preview-text">
                  Đây là trang khách hàng nhìn thấy. Tài khoản quản trị không đặt tour, nên
                  phần chọn số người và nút đặt tour được ẩn.
                </p>
                {departure && (
                  <p className="admin-preview-text">
                    Đợt {tour.dates[selectedDate]}: đã đặt{' '}
                    <strong>{departure.seats_booked}/{departure.seats_total}</strong> chỗ.
                  </p>
                )}
                <div className="admin-preview-actions">
                  <Link to="/admin/tours" className="admin-preview-btn">← Quản lý Tour</Link>
                  <Link to={`/admin/tours/edit/${tour.id}`} className="admin-preview-btn primary">
                    Sửa tour
                  </Link>
                </div>
              </div>
            ) : (
              <>
              {/* Chọn số người */}
              <div className="tour-people">
                <h3 className="info-label">Số người</h3>
                {/* Người lớn */}
                <div className="people-row">
                  <div className="people-label">
                    <span className="people-type">Người lớn</span>
                    <span className="people-note">{formatCurrency(tour.price)}/người</span>
                  </div>
                  <div className="people-counter">
                    <button
                      className="counter-btn"
                      onClick={giamNguoiLon}
                      disabled={adults <= 1}
                    >
                      <FaMinus size={12} />
                    </button>
                    <span className="counter-value">{adults}</span>
                    <button
                      className="counter-btn"
                      onClick={() => adjustCount(setAdults, adults, 1)}
                      disabled={hetChoThem}
                      title={hetChoThem ? 'Đã hết chỗ trống cho ngày này' : undefined}
                    >
                      <FaPlus size={12} />
                    </button>
                  </div>
                </div>
                {/* Trẻ em */}
                <div className="people-row">
                  <div className="people-label">
                    <span className="people-type">Trẻ em</span>
                    <span className="people-note">{formatCurrency(tour.price * 0.75)}/người</span>
                  </div>
                  <div className="people-counter">
                    <button
                      className="counter-btn"
                      onClick={() => adjustCount(setChildren, children, -1)}
                      disabled={children <= 0}
                    >
                      <FaMinus size={12} />
                    </button>
                    <span className="counter-value">{children}</span>
                    <button
                      className="counter-btn"
                      onClick={() => adjustCount(setChildren, children, 1)}
                      disabled={hetChoThem}
                      title={hetChoThem ? 'Đã hết chỗ trống cho ngày này' : undefined}
                    >
                      <FaPlus size={12} />
                    </button>
                  </div>
                </div>
                {/* Em bé */}
                <div className="people-row">
                  <div className="people-label">
                    <span className="people-type">Em bé</span>
                    <span className="people-note">
                      {infants >= adults ? 'Mỗi em bé cần 1 người lớn đi kèm' : 'Miễn phí'}
                    </span>
                  </div>
                  <div className="people-counter">
                    <button
                      className="counter-btn"
                      onClick={() => adjustCount(setInfants, infants, -1)}
                      disabled={infants <= 0}
                    >
                      <FaMinus size={12} />
                    </button>
                    <span className="counter-value">{infants}</span>
                    <button
                      className="counter-btn"
                      onClick={() => adjustCount(setInfants, infants, 1)}
                      disabled={duEmBe}
                      title={duEmBe ? 'Mỗi em bé cần 1 người lớn đi kèm' : undefined}
                    >
                      <FaPlus size={12} />
                    </button>
                  </div>
                </div>
              </div>

              {/* Tổng cộng */}
              <div className="tour-total">
                <span className="total-label">Tổng cộng:</span>
                <span className="total-value">{formatCurrency(totalPrice)}</span>
              </div>

              {/* Nút đặt tour */}
              <button
                className="booking-btn"
                onClick={handleBooking}
                disabled={khongDatDuoc}
                style={khongDatDuoc ? { opacity: 0.5, cursor: 'not-allowed' } : undefined}
              >
                {!departure ? 'Chưa có lịch khởi hành' : khongDatDuoc ? 'Không đủ chỗ' : 'Đặt tour ngay'}
              </button>
              </>
            )}
          </div>
        </div>

        {/* Mô tả tour */}
        <div className="tour-description-section">
          <h2 className="tour-desc-heading">Lịch trình có gì hay?</h2>
          <p className="tour-desc-text">{tour.description}</p>

          {/* Highlights */}
          {tour.highlights && tour.highlights.length > 0 && (
            <div className="tour-highlights">
              <h3 className="highlights-title">Điểm nổi bật</h3>
              <ul className="highlights-list">
                {tour.highlights.map((item, index) => (
                  <li key={index} className="highlight-item">
                    <FaCheckCircle className="highlight-icon" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {/* Lịch trình từng ngày, Bao gồm/Không bao gồm, Cần mang theo, Lưu ý */}
        <TourTripInfo tour={tour} />

        {/* Đánh giá của khách */}
        <div className="tour-description-section">
          <h2 className="tour-desc-heading">Đánh giá của khách</h2>
          {!reviews || reviews.review_count === 0 ? (
            <p className="tour-desc-text">Chưa có đánh giá. Hãy là người đầu tiên trải nghiệm tour này!</p>
          ) : (
            <>
              <p style={{ fontSize: '1.1rem' }}>
                <StarRating value={reviews.rating} size={22} /> <strong>{reviews.rating}/5</strong>
                <span style={{ color: '#888' }}> · {reviews.review_count} đánh giá</span>
              </p>
              {reviews.results.map((dg) => (
                <div key={dg.ma_dg} style={{ borderTop: '1px solid #eee', padding: '12px 0' }}>
                  <div>
                    <strong>{dg.nguoi_danh_gia}</strong> <StarRating value={dg.so_sao} size={14} />
                    <span style={{ color: '#888', fontSize: '0.85rem' }}>
                      {' '}· đi ngày {new Date(dg.ngay_khoi_hanh).toLocaleDateString('vi-VN')}
                    </span>
                  </div>
                  {dg.noi_dung && <p style={{ margin: '6px 0 0' }}>{dg.noi_dung}</p>}
                </div>
              ))}
            </>
          )}
        </div>
      </div>
    </div>
  );
};

export default TourDetailPage;
