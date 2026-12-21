import React, { useState, useEffect } from 'react';
import Sidebar from '../common/Sidebar';
import { formatCurrency } from '../../data/mockData';
import { getAllToursAdmin, deleteTour, setTourStatus, updateTour, errorMessages, laTrongNuoc } from '../../services/tourService';
import { Link, useNavigate } from 'react-router-dom';
import { FiSearch, FiEdit, FiEye, FiPlus, FiTrash2, FiPause, FiPlay, FiUsers, FiCalendar, FiLayers } from 'react-icons/fi';
import { notify, confirmDialog } from '../common/feedback';
import TourDepartureModal from './TourDepartureModal';
import DepartureAddModal from './DepartureAddModal';
import { formatNgay } from '../../utils/tripFormatters';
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
  const [staffModalDepId, setStaffModalDepId] = useState(null); // null = mọi chuyến của tour
  const [addModalTour, setAddModalTour] = useState(null);
  const [view, setView] = useState('tour'); // 'tour' | 'chuyen'
  const [hienChuyenCu, setHienChuyenCu] = useState(false);
  const homNay = new Date().toLocaleDateString('sv-SE'); // 'YYYY-MM-DD' theo giờ máy

  const capNhatTour = (updated) => {
    setTours((prev) => prev.map((t) => (t.id === updated.id ? { ...t, ...updated } : t)));
    setStaffModalTour((prev) => (prev && prev.id === updated.id ? { ...prev, ...updated } : prev));
  };

  const moPhanCong = (tour, depId = null) => {
    setStaffModalDepId(depId);
    setStaffModalTour(tour);
  };

  // Xoá 1 chuyến (ngày khởi hành) chưa có khách đặt: gửi lại danh sách ngày không có ngày đó
  const handleDeleteDeparture = async (tour, dep) => {
    const ok = await confirmDialog({
      title: 'Xoá chuyến?',
      message: `Xoá chuyến ${formatNgay(dep.date)} của tour "${tour.name}"?`,
      confirmText: 'Xoá chuyến',
      danger: true,
    });
    if (!ok) return;
    try {
      const dates = (tour.departures || []).map((d) => d.date).filter((d) => d !== dep.date);
      capNhatTour(await updateTour(tour.id, { dates }));
      notify.success('Đã xoá chuyến.');
    } catch (err) {
      notify.error(errorMessages(err).join('\n'));
    }
  };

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
          <div className="tour-view-toggle" role="group" aria-label="Cách xem">
            <button type="button" className={view === 'tour' ? 'active' : ''} onClick={() => setView('tour')}>
              <FiLayers size={14} /> Theo tour
            </button>
            <button type="button" className={view === 'chuyen' ? 'active' : ''} onClick={() => setView('chuyen')}>
              <FiCalendar size={14} /> Theo chuyến
            </button>
          </div>
          <Link to="/admin/tours/add" className="btn-add-tour">
            <FiPlus size={16} />
            Thêm
          </Link>
        </div>

        {loading && <p>Đang tải dữ liệu... (lần đầu có thể mất khoảng 50 giây vì máy chủ đang khởi động)</p>}
        {error && <p style={{ color: 'red' }}>Lỗi: {error}</p>}

        {/* Bảng danh sách tour */}
        {view === 'tour' && (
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
                  <td>
                    {tour.departure}
                    <div className="tour-name-sub">{(tour.departures || []).length} chuyến</div>
                  </td>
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
                      className="btn-add-trip"
                      onClick={() => setAddModalTour(tour)}
                    >
                      <FiCalendar size={14} />
                      Thêm chuyến
                    </button>
                    <button
                      className="btn-staff"
                      onClick={() => moPhanCong(tour)}
                    >
                      <FiUsers size={14} />
                      Phân công &amp; KS
                    </button>
                    <Link to={`/tour/${tour.id}`} className="btn-detail">
                      <FiEye size={14} />
                      Chi tiết
                    </Link>
                    <button
                      className={`btn-toggle-sale ${tour.status === 'NGUNG_BAN' ? 'is-paused' : ''}`}
                      onClick={() => handleToggleStatus(tour)}
                    >
                      {tour.status === 'NGUNG_BAN' ? <FiPlay size={14} /> : <FiPause size={14} />}
                      {tour.status === 'NGUNG_BAN' ? 'Mở bán' : 'Ngừng bán'}
                    </button>
                    <button
                      className="btn-delete-tour"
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

        )}

        {/* Theo chuyến: mỗi ngày khởi hành là 1 dòng riêng */}
        {view === 'chuyen' && (
          <label className="trip-show-past">
            <input type="checkbox" checked={hienChuyenCu} onChange={(e) => setHienChuyenCu(e.target.checked)} />
            Hiện cả chuyến đã khởi hành
          </label>
        )}
        {view === 'chuyen' && (
          <div className="tour-table-wrapper">
            <table className="tour-table trip-table">
              <thead>
                <tr>
                  <th>Tour</th>
                  <th>Ngày đi – về</th>
                  <th>Giá</th>
                  <th>Chỗ đã đặt</th>
                  <th>Trạng thái</th>
                  <th>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {filteredTours.flatMap((tour) =>
                  (tour.departures || []).map((dep) => ({ tour, dep }))
                )
                  .filter(({ dep }) => hienChuyenCu || dep.date >= homNay)
                  .sort((a, b) => a.dep.date.localeCompare(b.dep.date))
                  .map(({ tour, dep }) => (
                    <tr key={dep.id}>
                      <td className="tour-name-cell">
                        {tour.name}
                        <div className="tour-name-sub">{tour.destination} · Mã chuyến #{dep.id}</div>
                      </td>
                      <td>
                        {formatNgay(dep.date)} – {formatNgay(dep.end_date)}
                        {dep.holiday && <span className="trip-holiday">Lễ, Tết</span>}
                      </td>
                      <td className="trip-price">{formatCurrency(dep.price)}</td>
                      <td>
                        <strong>{dep.seats_booked ?? 0}</strong>/{dep.seats_total ?? 0}
                        <div className="tour-name-sub">còn {dep.seats_left ?? 0} chỗ</div>
                      </td>
                      <td>
                        {dep.date < homNay ? (
                          <span className="tour-status ngung">Đã khởi hành</span>
                        ) : (
                          <span className={`tour-status ${dep.status === 'MO_BAN' ? 'dang' : 'ngung'}`}>
                            {dep.status === 'MO_BAN' ? 'Mở bán' : 'Đã đóng'}
                          </span>
                        )}
                      </td>
                      <td className="tour-actions-cell">
                        <button className="btn-staff" onClick={() => moPhanCong(tour, dep.id)}>
                          <FiUsers size={14} />
                          Phân công &amp; KS
                        </button>
                        <button
                          className="btn-delete-tour"
                          onClick={() => handleDeleteDeparture(tour, dep)}
                          disabled={(dep.seats_booked ?? 0) > 0}
                          title={(dep.seats_booked ?? 0) > 0 ? 'Chuyến đã có khách đặt, không xoá được' : ''}
                        >
                          <FiTrash2 size={14} />
                          Xoá chuyến
                        </button>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
            {filteredTours.every((t) => !(t.departures || []).length) && !loading && (
              <p className="tour-name-sub">Chưa có chuyến nào. Bấm &quot;Thêm chuyến&quot; ở chế độ Theo tour.</p>
            )}
          </div>
        )}

        <TourDepartureModal
          tour={staffModalTour}
          onlyDepId={staffModalDepId}
          onClose={() => setStaffModalTour(null)}
          onTourUpdated={capNhatTour}
        />
        {addModalTour && (
          <DepartureAddModal
            tour={addModalTour}
            onClose={() => setAddModalTour(null)}
            onTourUpdated={capNhatTour}
          />
        )}
      </main>
    </div>
  );
};

export default TourManagementPage;
