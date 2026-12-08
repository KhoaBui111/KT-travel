import React, { useState, useEffect } from 'react';
import Sidebar from '../common/Sidebar';
import { formatCurrency } from '../../data/mockData';
import { getAllToursAdmin, deleteTour, setTourStatus, errorMessages, laTrongNuoc } from '../../services/tourService';
import { Link, useNavigate } from 'react-router-dom';
import { FiSearch, FiEdit, FiEye, FiPlus, FiTrash2, FiPause, FiPlay, FiUsers, FiX } from 'react-icons/fi';
import { notify, confirmDialog } from '../common/feedback';
import { formatNgay } from '../../utils/tripFormatters';
import DepartureStaffPanel from './DepartureStaffPanel';
import DepartureHotelsPanel from './DepartureHotelsPanel';
import './TourManagementPage.css';

/**
 * TourManagementPage - Trang quản lý danh sách tour
 * Hiển thị bảng tour với tìm kiếm, lọc, thêm mới
 */
const TourManagementPage = () => {
  const navigate = useNavigate();
  const [searchTerm, setSearchTerm] = useState('');
  const [filterRegion, setFilterRegion] = useState('all');
  const [tours, setTours] = useState([]);       // dữ liệu lấy từ API
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [staffModalTour, setStaffModalTour] = useState(null);

  // Lấy danh sách tour từ Backend khi mở trang
  useEffect(() => {
    getAllToursAdmin()
      .then(setTours)
      .catch((err) => setError(errorMessages(err).join(' ')))
      .finally(() => setLoading(false));
  }, []);

  // Xoá tour: hỏi xác nhận → gọi API → bỏ tour khỏi danh sách đang hiển thị
  const handleDelete = async (tour) => {
    const ok = await confirmDialog({
      title: 'Xoá tour?',
      message: `Xoá tour "${tour.name}"?`,
      confirmText: 'Xoá',
      danger: true,
    });
    if (!ok) return;
    try {
      await deleteTour(tour.id);
      setTours((prev) => prev.filter((t) => t.id !== tour.id));
    } catch (err) {
      notify.error(errorMessages(err).join('\n'));
    }
  };

  // Ngừng bán / Mở bán lại: tour ngừng bán bị ẩn khỏi trang khách, đơn cũ vẫn giữ nguyên
  const handleToggleStatus = async (tour) => {
    const ngung = tour.status !== 'NGUNG_BAN';
    const ok = await confirmDialog({
      title: ngung ? `Ngừng bán tour "${tour.name}"?` : `Mở bán lại tour "${tour.name}"?`,
      message: ngung ? 'Tour sẽ bị ẩn khỏi trang khách, các đơn đã đặt vẫn giữ nguyên.' : undefined,
      confirmText: ngung ? 'Ngừng bán' : 'Mở bán',
    });
    if (!ok) return;
    try {
      const moi = await setTourStatus(tour.id, ngung ? 'NGUNG_BAN' : 'DANG_BAN');
      setTours((prev) => prev.map((t) => (t.id === tour.id ? { ...t, status: moi.status } : t)));
    } catch (err) {
      notify.error(errorMessages(err).join('\n'));
    }
  };

  // Lọc tours theo tìm kiếm và vùng miền
  // Trong nước / ngoài nước dựa vào quốc gia (country = "Việt Nam" là trong nước)
  const filteredTours = tours.filter(tour => {
    const matchSearch = tour.name.toLowerCase().includes(searchTerm.toLowerCase());
    const matchFilter = filterRegion === 'all'
      || (filterRegion === 'domestic' ? laTrongNuoc(tour) : !laTrongNuoc(tour));
    return matchSearch && matchFilter;
  });

  return (
    <div className="admin-layout">
      <Sidebar />
      <main className="admin-main">
        <h1 className="page-title">Quản lý Tour</h1>

        {/* Header: Search + Filter + Thêm */}
        <div className="tour-mgmt-header">
          <div className="tour-mgmt-search">
            <FiSearch className="search-icon" />
            <input
              type="text"
              placeholder="Tìm kiếm tour..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="search-input"
            />
          </div>
          <select
            className="tour-mgmt-filter"
            value={filterRegion}
            onChange={(e) => setFilterRegion(e.target.value)}
          >
            <option value="all">Tất cả</option>
            <option value="domestic">Tour trong nước</option>
            <option value="international">Tour ngoài nước</option>
          </select>
          <Link to="/admin/tours/add" className="btn-add-tour">
            <FiPlus size={16} />
            Thêm
          </Link>
        </div>

        {loading && <p>Đang tải dữ liệu... (lần đầu có thể mất khoảng 50 giây vì máy chủ đang khởi động)</p>}
        {error && <p style={{ color: 'red' }}>Lỗi: {error}</p>}

        {/* Bảng danh sách tour */}
        <div className="tour-table-wrapper">
          <table className="tour-table">
            <thead>
              <tr>
                <th>Hình</th>
                <th>Tên tour</th>
                <th>Giá</th>
                <th>Thời lượng</th>
                <th>Khởi hành</th>
                <th>Trạng thái</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {filteredTours.map((tour) => (
                <tr key={tour.id}>
                  <td>
                    <img
                      src={tour.image || 'https://images.unsplash.com/photo-1488646953014-85cb44e25828?w=600&h=400&fit=crop'}
                      alt={tour.name}
                      className="tour-thumbnail"
                    />
                  </td>
                  <td className="tour-name-cell">
                    {tour.name}
                    <div className="tour-name-sub">
                      {tour.destination}
                      {!laTrongNuoc(tour) && tour.country !== tour.destination ? ` · ${tour.country}` : ''}
                    </div>
                  </td>
                  <td>{formatCurrency(tour.price)}</td>
                  <td>{tour.duration}</td>
                  <td>{tour.departure}</td>
                  <td>
                    <span className={`tour-status ${tour.status === 'NGUNG_BAN' ? 'ngung' : 'dang'}`}>
                      {tour.status === 'NGUNG_BAN' ? 'Ngừng bán' : 'Đang bán'}
                    </span>
                  </td>
                  <td className="tour-actions-cell">
                    <button
                      className="btn-edit"
                      onClick={() => navigate(`/admin/tours/edit/${tour.id}`)}
                    >
                      <FiEdit size={14} />
                      Sửa
                    </button>
                    <button
                      className="btn-edit"
                      style={{ background: '#0ea5e9' }}
                      onClick={() => setStaffModalTour(tour)}
                    >
                      <FiUsers size={14} />
                      Phân công &amp; KS
                    </button>
                    <Link to={`/tour/${tour.id}`} className="btn-detail">
                      <FiEye size={14} />
                      Chi tiết
                    </Link>
                    <button
                      className="btn-edit"
                      style={{ background: tour.status === 'NGUNG_BAN' ? '#198754' : '#6c757d' }}
                      onClick={() => handleToggleStatus(tour)}
                    >
                      {tour.status === 'NGUNG_BAN' ? <FiPlay size={14} /> : <FiPause size={14} />}
                      {tour.status === 'NGUNG_BAN' ? 'Mở bán' : 'Ngừng bán'}
                    </button>
                    <button
                      className="btn-edit"
                      style={{ background: '#dc3545' }}
                      onClick={() => handleDelete(tour)}
                    >
                      <FiTrash2 size={14} />
                      Xoá
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {staffModalTour && (
          <div
            style={{
              position: 'fixed',
              inset: 0,
              background: 'rgba(15, 23, 42, 0.5)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              padding: 16,
              zIndex: 1200,
            }}
            onMouseDown={() => setStaffModalTour(null)}
          >
            <div
              style={{
                width: '100%',
                maxWidth: 780,
                maxHeight: '85vh',
                overflowY: 'auto',
                background: '#fff',
                borderRadius: 14,
                padding: 24,
                boxShadow: '0 18px 40px rgba(0,0,0,0.2)',
              }}
              role="dialog"
              aria-modal="true"
              onMouseDown={(e) => e.stopPropagation()}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16, gap: 12 }}>
                <h2 style={{ margin: 0, fontSize: '1.15rem', fontWeight: 800 }}>
                  Phân công &amp; Khách sạn — {staffModalTour.name}
                </h2>
                <button
                  type="button"
                  onClick={() => setStaffModalTour(null)}
                  style={{ width: 32, height: 32, borderRadius: 8, background: '#f1f5f9', display: 'flex', alignItems: 'center', justifyContent: 'center' }}
                >
                  <FiX size={18} />
                </button>
              </div>

              {!staffModalTour.departures || staffModalTour.departures.length === 0 ? (
                <p style={{ color: '#64748b' }}>
                  Tour này chưa có lịch khởi hành nào. Hãy bấm &quot;Sửa&quot; để thêm ngày khởi hành trước.
                </p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                  {staffModalTour.departures.map((dep) => (
                    <div key={dep.id} style={{ border: '1px solid #e2e8f0', borderRadius: 10, padding: 14 }}>
                      <div style={{ fontWeight: 700, marginBottom: 6 }}>
                        Ngày khởi hành: {formatNgay(dep.date)}
                        <span style={{ color: '#64748b', fontWeight: 600, marginLeft: 8, fontSize: 13 }}>
                          ({dep.seats_booked ?? 0}/{dep.seats_total ?? 0} chỗ)
                        </span>
                      </div>
                      <DepartureStaffPanel maLkh={dep.id} />
                      <DepartureHotelsPanel maLkh={dep.id} />
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
};

export default TourManagementPage;
