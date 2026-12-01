import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { FiSearch, FiEye } from 'react-icons/fi';
import Sidebar from '../common/Sidebar';
import { formatCurrency } from '../../data/mockData';
import { getMyBookings, TRANG_THAI_DON, PHUONG_THUC_TT } from '../../services/bookingService';
import '../public/TransactionDetailPage.css'; // dùng chung class màu trạng thái (status-*)
import './CustomerTourPage.css';

/**
 * CustomerTourPage - Admin quản lý đơn đặt tour
 * GET /api/bookings/?trang_thai=..&q=..  (tài khoản QUAN_TRI thấy MỌI đơn)
 *   q: "#12" = đúng mã đơn 12 · chữ = tên / email / SĐT liên hệ / tên tour
 */
const ngay = (iso) => (iso ? new Date(iso).toLocaleDateString('vi-VN') : '—');

const CustomerTourPage = () => {
  const [searchTerm, setSearchTerm] = useState('');
  const [filterStatus, setFilterStatus] = useState('');
  const [bookings, setBookings] = useState(null);
  const [error, setError] = useState('');

  // Gõ xong 400ms mới gọi API (không gọi mỗi lần bấm phím)
  useEffect(() => {
    const hen = setTimeout(() => {
      setError('');
      getMyBookings({ trang_thai: filterStatus, q: searchTerm.trim() })
        .then(setBookings)
        .catch((err) => setError(err.message));
    }, 400);
    return () => clearTimeout(hen);
  }, [searchTerm, filterStatus]);

  return (
    <div className="admin-layout">
      <Sidebar />
      <main className="admin-main">
        <h1 className="page-title">Quản lý đơn đặt tour</h1>

        {/* Header: Search + Filter */}
        <div className="customer-tour-header">
          <div className="customer-tour-search">
            <FiSearch className="search-icon" />
            <input
              type="text"
              placeholder="Tìm #mã đơn, tên, email, SĐT, tên tour"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="search-input"
            />
          </div>
          <select
            className="customer-tour-filter"
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value)}
          >
            <option value="">Tất cả trạng thái</option>
            {Object.entries(TRANG_THAI_DON).map(([ma, tt]) => (
              <option key={ma} value={ma}>{tt.label}</option>
            ))}
          </select>
        </div>

        {error && <p style={{ color: '#e53935' }}>{error}</p>}

        {/* Bảng danh sách đơn */}
        <div className="customer-tour-table-wrapper">
          <table className="customer-tour-table">
            <thead>
              <tr>
                <th>Mã đơn</th>
                <th>Khách liên hệ</th>
                <th>Tên tour</th>
                <th>Khởi hành</th>
                <th>Số khách</th>
                <th>Tổng tiền</th>
                <th>Thanh toán</th>
                <th>Trạng thái</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {bookings === null && !error && (
                <tr><td colSpan={9} style={{ textAlign: 'center' }}>Đang tải...</td></tr>
              )}
              {bookings?.length === 0 && (
                <tr><td colSpan={9} style={{ textAlign: 'center' }}>Không có đơn nào.</td></tr>
              )}
              {bookings?.map((b) => {
                const tt = TRANG_THAI_DON[b.trang_thai] || {};
                return (
                  <tr key={b.id}>
                    <td className="ticket-code">#{b.id}</td>
                    <td>
                      <div>{b.ho_ten_lien_he}</div>
                      <small style={{ color: '#888' }}>{b.sdt_lien_he}</small>
                    </td>
                    <td>{b.ten_tour}</td>
                    <td>{ngay(b.ngay_khoi_hanh)}</td>
                    <td>{b.hanh_khach.length}</td>
                    <td>{formatCurrency(b.tong_tien)}</td>
                    <td>{PHUONG_THUC_TT[b.phuong_thuc_tt]}</td>
                    <td><span className={`status-badge ${tt.className}`}>{tt.label}</span></td>
                    <td className="customer-actions-cell">
                      <Link to={`/admin/customer/${b.id}`} className="btn-detail-blue">
                        <FiEye size={14} />
                        Chi tiết
                      </Link>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </main>
    </div>
  );
};

export default CustomerTourPage;
