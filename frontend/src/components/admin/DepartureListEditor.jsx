import React, { useState } from 'react';
import { FiPlus, FiX, FiUsers, FiClock, FiMapPin, FiHome } from 'react-icons/fi';
import { formatDate } from '../../services/tourService';
import { formatGio } from '../../utils/tripFormatters';
import DepartureStaffPanel from './DepartureStaffPanel';
import DepartureHotelsPanel from './DepartureHotelsPanel';

/**
 * DepartureListEditor - Quản lý danh sách ngày khởi hành trong AddTourPage:
 * - Thêm / xoá ngày khởi hành, nhập số chỗ mặc định
 * - Nhập giờ tập trung + điểm tập trung cho từng lịch khởi hành
 * - Mở phân công nhân viên trực tiếp với các lịch khởi hành đã lưu (có id)
 */
const DepartureListEditor = ({
  departures,
  seats,
  newDate,
  onNewDateChange,
  onSeatsChange,
  onDeparturesChange,
  staffList,
  soDem = null,
}) => {
  const [expandedPanel, setExpandedPanel] = useState(null); // { id, tab: 'staff' | 'hotels' }

  const togglePanel = (depId, tab) => {
    setExpandedPanel((prev) =>
      prev && prev.id === depId && prev.tab === tab ? null : { id: depId, tab }
    );
  };

  const handleAddDate = () => {
    if (!newDate) return;
    if (!departures.some((d) => d.date === newDate)) {
      const next = [
        ...departures,
        { date: newDate, meeting_time: '', meeting_point: '' },
      ].sort((a, b) => a.date.localeCompare(b.date));
      onDeparturesChange(next);
    }
    onNewDateChange('');
  };

  const handleRemoveDate = (date) => {
    onDeparturesChange(departures.filter((d) => d.date !== date));
  };

  const handleFieldChange = (date, field, value) => {
    onDeparturesChange(
      departures.map((d) => (d.date === date ? { ...d, [field]: value } : d))
    );
  };

  return (
    <div className="form-group">
      <label className="form-label">Lịch khởi hành (ngày, giờ &amp; điểm tập trung)</label>
      <div className="inline-add">
        <input
          type="date"
          value={newDate}
          onChange={(e) => onNewDateChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              handleAddDate();
            }
          }}
          className="form-input"
        />
        <button
          type="button"
          className="btn-inline-add"
          onClick={handleAddDate}
          disabled={!newDate}
        >
          <FiPlus size={16} /> Thêm ngày
        </button>
      </div>

      <input
        type="number"
        name="seats"
        min="1"
        max="500"
        value={seats}
        onChange={onSeatsChange}
        placeholder="Số chỗ cho mỗi ngày mới thêm (để trống = 30 chỗ)"
        className="form-input"
        style={{ marginTop: 8 }}
      />

      {departures.length > 0 ? (
        <div className="departure-cards">
          {departures.map((dep) => {
            const isStaffOpen =
              dep.id && expandedPanel?.id === dep.id && expandedPanel?.tab === 'staff';
            const isHotelsOpen =
              dep.id && expandedPanel?.id === dep.id && expandedPanel?.tab === 'hotels';
            return (
              <div key={dep.date} className="departure-card">
                <div className="departure-card-head">
                  <div className="departure-card-title">
                    <span className="departure-date-badge">{formatDate(dep.date)}</span>
                    {dep.seats_total !== undefined && (
                      <span className="departure-seats-meta">
                        Đã đặt {dep.seats_booked ?? 0}/{dep.seats_total} chỗ
                      </span>
                    )}
                  </div>

                  <div className="departure-card-actions">
                    {dep.id && (
                      <>
                        <button
                          type="button"
                          className={`btn-dep-staff ${isStaffOpen ? 'active' : ''}`}
                          onClick={() => togglePanel(dep.id, 'staff')}
                        >
                          <FiUsers size={14} />
                          {isStaffOpen ? 'Ẩn phân công' : 'Phân công nhân viên'}
                        </button>
                        <button
                          type="button"
                          className={`btn-dep-staff ${isHotelsOpen ? 'active' : ''}`}
                          onClick={() => togglePanel(dep.id, 'hotels')}
                        >
                          <FiHome size={14} />
                          {isHotelsOpen ? 'Ẩn khách sạn' : 'Khách sạn'}
                        </button>
                      </>
                    )}
                    <button
                      type="button"
                      className="btn-dep-remove"
                      onClick={() => handleRemoveDate(dep.date)}
                      title="Xoá ngày"
                    >
                      <FiX size={15} />
                    </button>
                  </div>
                </div>

                <div className="departure-card-fields">
                  <div className="dep-field">
                    <label>
                      <FiClock size={12} /> Giờ tập trung
                    </label>
                    <input
                      type="time"
                      className="form-input"
                      value={formatGio(dep.meeting_time)}
                      onChange={(e) =>
                        handleFieldChange(dep.date, 'meeting_time', e.target.value)
                      }
                    />
                  </div>
                  <div className="dep-field">
                    <label>
                      <FiMapPin size={12} /> Điểm tập trung
                    </label>
                    <input
                      type="text"
                      className="form-input"
                      value={dep.meeting_point || ''}
                      onChange={(e) =>
                        handleFieldChange(dep.date, 'meeting_point', e.target.value)
                      }
                      placeholder="VD: Cổng số 2 Sân bay Tân Sơn Nhất"
                    />
                  </div>
                </div>

                {isStaffOpen && (
                  <DepartureStaffPanel maLkh={dep.id} staffList={staffList} />
                )}
                {isHotelsOpen && <DepartureHotelsPanel maLkh={dep.id} soDem={soDem} />}
              </div>
            );
          })}
        </div>
      ) : (
        <p className="field-hint">Chưa có ngày khởi hành nào.</p>
      )}
    </div>
  );
};

export default DepartureListEditor;
