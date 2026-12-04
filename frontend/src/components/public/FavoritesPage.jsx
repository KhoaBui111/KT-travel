import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import Header from '../common/Header';
import TourCard from '../common/TourCard';
import { getFavorites } from '../../services/bookingService';

const FavoritesPage = () => {
  const navigate = useNavigate();
  const [tours, setTours] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!localStorage.getItem('authToken')) {
      navigate('/login', { replace: true });
      return;
    }
    getFavorites().then(setTours).catch(() => setTours([])).finally(() => setLoading(false));
    const handleFavorite = (event) => {
      if (!event.detail.favorite) {
        setTours((current) => current.filter((tour) => tour.id !== event.detail.id));
      }
    };
    window.addEventListener('favoriteChanged', handleFavorite);
    return () => window.removeEventListener('favoriteChanged', handleFavorite);
  }, [navigate]);

  return (
    <><Header /><main className="container" style={{ padding: '32px 0' }}>
      <h1>Tour yêu thích</h1>
      {loading ? <p>Đang tải danh sách...</p> : tours.length ? (
        <div className="tour-grid">{tours.map((tour) => <TourCard key={tour.id} tour={tour} />)}</div>
      ) : <section><p>Bạn chưa lưu tour nào.</p>
        <Link className="btn-primary" to="/search">Khám phá tour</Link></section>}
    </main></>
  );
};

export default FavoritesPage;
