import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { FiSearch } from 'react-icons/fi';
import Header from '../common/Header';
import TourCard from '../common/TourCard';
import { getPublicTours, DEFAULT_IMAGE } from '../../services/tourService';
import { formatCurrency } from '../../data/mockData';
import './HomePage.css';

// Điểm đến phổ biến: chỉ cần sửa danh sách tên này.
// Ảnh và giá "từ ..." lấy từ chính các tour có điểm đến (diem_den) trùng tên,
// nên khi admin gắn ảnh cho tour thì ảnh ở đây tự đổi theo.
const DIEM_DEN_PHO_BIEN = ['Hà Giang', 'Phú Quốc', 'Nhật Bản', 'Hàn Quốc'];

const taoDiemDen = (tours) =>
  DIEM_DEN_PHO_BIEN.map((ten) => {
    const cungDiemDen = tours.filter((t) => t.destination === ten);
    const coAnh = cungDiemDen.find((t) => t.image && t.image !== DEFAULT_IMAGE);
    const giaThapNhat = cungDiemDen.length
      ? Math.min(...cungDiemDen.map((t) => t.price))
      : null;
    return {
      ten,
      anh: coAnh ? coAnh.image : DEFAULT_IMAGE,
      soTour: cungDiemDen.length,
      giaThapNhat,
    };
  });

/**
 * HomePage Component - Trang chủ KT Travel
 * Bao gồm: Hero Banner, Destinations, Sản phẩm nổi bật, Footer
 */
const HomePage = () => {
  const navigate = useNavigate();
  const [searchTerm, setSearchTerm] = useState('');
  const [tours, setTours] = useState([]);       // tour lấy từ API
  const [loading, setLoading] = useState(true);

  // Mở trang chủ -> gọi API lấy danh sách tour
  useEffect(() => {
    getPublicTours()
      .then(setTours)
      .catch(() => setTours([]))
      .finally(() => setLoading(false));
  }, []);

  // Xử lý tìm kiếm từ Hero Banner
  const handleSearch = (e) => {
    e.preventDefault();
    if (searchTerm.trim()) {
      navigate('/search?q=' + encodeURIComponent(searchTerm.trim()));
    } else {
      navigate('/search');
    }
  };

  return (
    <div className="homepage">
      {/* Header - Tự động nhận diện trạng thái đăng nhập qua localStorage và sự kiện authChange */}
      <Header />

      {/* Hero Banner Section */}
      <section className="hero-banner">
        <div className="hero-overlay" />
        <div className="hero-content">
          <h1 className="hero-title">Khám phá Thế giới cùng KT Travel</h1>
          <p className="hero-subtitle">
            Hàng ngàn tour du lịch trong nước và quốc tế đang chờ bạn khám phá
          </p>
          {/* Thanh tìm kiếm */}
          <form className="hero-search" onSubmit={handleSearch}>
            <input
              type="text"
              className="hero-search-input"
              placeholder="Bạn muốn đi đâu?"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
            <button type="submit" className="hero-search-btn">
              <FiSearch size={20} />
              <span>Tìm kiếm</span>
            </button>
          </form>
        </div>
      </section>

      {/* Destinations Section - Điểm đến phổ biến */}
      <section className="destinations-section">
        <div className="container">
          <h2 className="section-title">Điểm đến phổ biến</h2>
          <div className="destinations-grid">
            {taoDiemDen(tours).map((dest) => (
              <Link
                to={`/search?q=${encodeURIComponent(dest.ten)}`}
                className="destination-item"
                key={dest.ten}
              >
                <div className="destination-image">
                  <img src={dest.anh} alt={dest.ten} />
                </div>
                <span className="destination-name">{dest.ten}</span>
                {dest.giaThapNhat !== null && (
                  <span className="destination-meta">
                    {dest.soTour} tour · từ {formatCurrency(dest.giaThapNhat)}
                  </span>
                )}
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* Sản phẩm nổi bật Section */}
      <section className="featured-section">
        <div className="container">
          <h2 className="section-title">Sản phẩm nổi bật</h2>
          {loading && <p>Đang tải tour... (lần đầu có thể mất khoảng 50 giây)</p>}
          {!loading && tours.length === 0 && <p>Chưa có tour nào.</p>}
          <div className="tours-grid">
            {tours.map((tour) => (
              <TourCard key={tour.id} tour={tour} />
            ))}
          </div>
        </div>
      </section>
    </div>
  );
};

export default HomePage;
