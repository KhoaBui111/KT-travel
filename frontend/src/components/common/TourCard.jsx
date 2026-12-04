import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { FiHeart, FiMapPin } from 'react-icons/fi';
import { MdFlight } from 'react-icons/md';
import { formatCurrency } from '../../data/mockData';
import StarRating from './StarRating';
import { addFavorite, removeFavorite } from '../../services/bookingService';
import { notify } from './feedback';
import { CancellationBadge } from './CancellationPolicy';
import './TourCard.css';

/**
 * TourCard Component - Card hiển thị thông tin tour
 * Thiết kế: Ảnh + badge thời gian, country tag, tên tour, 
 * khởi hành, hãng bay, giá, nút chi tiết
 */
const DEFAULT_IMAGE =
  'https://images.unsplash.com/photo-1488646953014-85cb44e25828?w=600&h=400&fit=crop';

const TourCard = ({ tour }) => {
  const navigate = useNavigate();
  const [favorite, setFavorite] = useState(Boolean(tour.is_favorite));
  const [savingFavorite, setSavingFavorite] = useState(false);
  const {
    id,
    name,
    duration,
    price,
    departure,
    airline = 'Đang cập nhật',
    country = 'Việt Nam',
    rating,
    review_count = 0,
  } = tour;
  const image = tour.image || DEFAULT_IMAGE;
  const toggleFavorite = async (event) => {
    event.preventDefault();
    if (!localStorage.getItem('authToken')) {
      notify.info('Vui lòng đăng nhập để lưu tour yêu thích.');
      navigate('/login');
      return;
    }
    setSavingFavorite(true);
    try {
      if (favorite) await removeFavorite(id);
      else await addFavorite(id);
      setFavorite(!favorite);
      window.dispatchEvent(new CustomEvent('favoriteChanged', {
        detail: { id, favorite: !favorite },
      }));
    } catch (error) {
      notify.error(error.detail || 'Không thể cập nhật tour yêu thích.');
    } finally {
      setSavingFavorite(false);
    }
  };
  return (
    <div className="tour-card">
      {/* Ảnh tour + badge */}
      <div className="tour-card-image">
        <img 
          src={image} 
          alt={name}
          loading="lazy"
        />
        <span className="tour-card-badge">{duration}</span>
        <button type="button" onClick={toggleFavorite} disabled={savingFavorite}
          aria-label={favorite ? 'Bỏ yêu thích' : 'Thêm vào yêu thích'}
          className="tour-favorite-button">
          <FiHeart fill={favorite ? 'currentColor' : 'none'} />
        </button>
      </div>

      {/* Nội dung */}
      <div className="tour-card-content">
        {tour.departures?.[0] && <CancellationBadge departure={tour.departures[0]} />}
        {/* Country tag */}
        <span className="tour-card-country">{country}</span>

        {/* Tên tour */}
        <h3 className="tour-card-title">{name}</h3>

        {/* Đánh giá */}
        {review_count > 0 && (
          <div className="tour-card-rating">
            <StarRating value={rating || 0} size={14} />
            <span className="tour-card-rating-score">{Number(rating || 0).toFixed(1)}</span>
            <span className="tour-card-rating-count">({review_count} đánh giá)</span>
          </div>
        )}

        {/* Thông tin khởi hành */}
        <div className="tour-card-info">
          <div className="tour-card-info-item">
            <FiMapPin className="tour-card-icon" />
            <span>Khởi hành từ {departure}</span>
          </div>
          <div className="tour-card-info-item">
            <MdFlight className="tour-card-icon" />
            <span>{airline}</span>
          </div>
        </div>

        {/* Divider */}
        <div className="tour-card-divider"></div>

        {/* Giá + Button */}
        <div className="tour-card-footer">
          <div className="tour-card-price">
            <span className="price-label">Giá Từ</span>
            <span className="price-value">{formatCurrency(price)}</span>
          </div>
          <Link to={`/tour/${id}`} className="tour-card-btn">
            Chi tiết
          </Link>
        </div>
      </div>
    </div>
  );
};

export default TourCard;
