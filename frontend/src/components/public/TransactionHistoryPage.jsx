import React, { useEffect, useState } from 'react';
import { useNavigate, Navigate } from 'react-router-dom';
import { FiEye } from 'react-icons/fi';
import Header from '../common/Header';
import { formatCurrency } from '../../data/mockData';
import { getMyBookings, TRANG_THAI_DON } from '../../services/bookingService';
import './TransactionHistoryPage.css';
import './TransactionDetailPage.css'; // dùng chung class màu trạng thái (status-*)

/**
 * TransactionHistoryPage - Lịch sử đặt tour của khách đang đăng nhập
 * Dữ liệu: GET /api/bookings/ (bảng don_dat_tour, chỉ đơn của tài khoản này)
 */
const TransactionHistoryPage = () => {
  const navigate = useNavigate();
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const daDangNhap = !!localStorage.getItem('authToken');

  useEffect(() => {
    if (!daDangNhap) return;
    getMyBookings()
      .then(setBookings)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [daDangNhap]);

  if (!daDangNhap) return <Navigate to="/login" replace />;

  return (
    <div className="transaction-history-page">
      {/* Header - đã đăng nhập */}
      <Header isLoggedIn={true} />

      <div className="container">
        <h1 className="history-heading">Lịch sử đặt tour</h1>

        {loading && <div className="history-empty"><p>Đang tải...</p></div>}
        {error && <div className="history-empty"><p>⚠️ {error}</p></div>}

        {!loading && !error && bookings.length > 0 && (
          <div className="history-table-wrapper">
            <table className="history-table">
              <thead>
                <tr>
                  <th>Mã đơn</th>
                  <th>Tên tour</th>
                  <th>Khởi hành</th>
                  <th>Tổng tiền</th>
                  <th>Số khách</th>
                  <th>Trạng thái</th>
                  <th>Chi tiết</th>
                </tr>
              </thead>
              <tbody>
                {bookings.map((b, index) => {
                  const tt = TRANG_THAI_DON[b.trang_thai] || { label: b.trang_thai };
                  return (
                    <tr key={b.id} className={index % 2 === 0 ? 'row-even' : 'row-odd'}>
                      <td className="td-ticket">#{b.id}</td>
                      <td className="td-tour">
                        <span className="tour-name-text">{b.ten_tour}</span>
                      </td>
                      <td>{new Date(b.ngay_khoi_hanh).toLocaleDateString('vi-VN')}</td>
                      <td className="td-price">{formatCurrency(b.tong_tien)}</td>
                      <td className="td-quantity">{b.hanh_khach.length}</td>
                      <td><span className={tt.className}>{tt.label}</span></td>
                      <td>
                        <button
                          className="detail-btn"
                          onClick={() => navigate(`/transaction/${b.id}`)}
                          title="Xem chi tiết"
                        >
                          <FiEye size={18} />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Thông báo nếu chưa đặt tour nào */}
        {!loading && !error && bookings.length === 0 && (
          <div className="history-empty">
            <p>Bạn chưa đặt tour nào.</p>
          </div>
        )}
      </div>
    </div>
  );
};

export default TransactionHistoryPage;
