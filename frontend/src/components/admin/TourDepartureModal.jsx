import React, { useState } from 'react';
import { FiX, FiEdit, FiCheck, FiClock, FiMapPin } from 'react-icons/fi';
import { updateTour, errorMessages } from '../../services/tourService';
import { formatGio, formatNgay, parseSoDem } from '../../utils/tripFormatters';
import { notify } from '../common/feedback';
import DepartureStaffPanel from './DepartureStaffPanel';
import DepartureHotelsPanel from './DepartureHotelsPanel';
import './TourDepartureModal.css';

const DepartureMeetingEditor = ({ tourId, dep, onSaved }) => {
  const [editing, setEditing] = useState(false);
  const [meetingTime, setMeetingTime] = useState('');
  const [meetingPoint, setMeetingPoint] = useState('');
  const [saving, setSaving] = useState(false);

  const gio = formatGio(dep.meeting_time);
  const diem = (dep.meeting_point || '').trim();
  const hasMeeting = Boolean(gio || diem);

  const startEdit = () => {
    setMeetingTime(gio);
    setMeetingPoint(dep.meeting_point || '');
    setEditing(true);
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      const updated = await updateTour(tourId, {
        departures: [
          {
            id: dep.id,
            meeting_time: meetingTime.trim() || null,
            meeting_point: meetingPoint.trim() || null,
          },
        ],
      });
      onSaved(updated);
      setEditing(false);
      notify.success('Đã lưu điểm tập trung.');
    } catch (err) {
      notify.error(errorMessages(err).join('\n'));
    } finally {
      setSaving(false);
    }
  };

  if (editing) {
    return (
      <div className="dep-meeting-edit">
        <div className="dep-meeting-inputs">
          <div className="dep-meeting-field dep-meeting-time">
            <label>
              <FiClock size={12} /> Giờ tập trung
            </label>
            <input
              type="time"
              className="form-input"
              value={meetingTime}
              onChange={(e) => setMeetingTime(e.target.value)}
              disabled={saving}
            />
          </div>
          <div className="dep-meeting-field dep-meeting-point">
            <label>
              <FiMapPin size={12} /> Điểm tập trung
            </label>
            <input
              type="text"
              maxLength={255}
              className="form-input"
              placeholder="VD: Cổng T2 Sân bay Nội Bài"
              value={meetingPoint}
              onChange={(e) => setMeetingPoint(e.target.value)}
              disabled={saving}
            />
          </div>
        </div>
        <div className="dep-meeting-actions">
          <button
            type="button"
            className="btn-meeting-save"
            onClick={handleSave}
            disabled={saving}
          >
            <FiCheck size={14} /> {saving ? 'Đang lưu...' : 'Lưu'}
          </button>
          <button
            type="button"
            className="btn-meeting-cancel"
            onClick={() => setEditing(false)}
            disabled={saving}
          >
            Huỷ
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="dep-meeting-row">
      <div className="dep-meeting-text">
        {hasMeeting ? (
          <span>
            <strong>Tập trung:</strong> {[gio, diem].filter(Boolean).join(' – ')}
          </span>
        ) : (
          <span className="dep-meeting-missing">Chưa có điểm tập trung</span>
        )}
      </div>
      <button type="button" className="btn-meeting-edit" onClick={startEdit}>
        <FiEdit size={12} /> Sửa
      </button>
    </div>
  );
};

/**
 * TourDepartureModal - Modal quản lý điểm tập trung, phân công nhân viên,
 * và khách sạn lưu trú cho các đợt khởi hành của 1 tour.
 */
const TourDepartureModal = ({ tour, onClose, onTourUpdated, onlyDepId = null }) => {
  if (!tour) return null;
  const soDem = parseSoDem(tour.duration);
  // Mở từ chế độ "Theo chuyến": chỉ hiện đúng chuyến được chọn
  const dsChuyen = (tour.departures || []).filter((d) => onlyDepId == null || d.id === onlyDepId);

  return (
    <div className="tour-dep-modal-overlay" onMouseDown={onClose}>
      <div
        className="tour-dep-modal"
        role="dialog"
        aria-modal="true"
        onMouseDown={(e) => e.stopPropagation()}
      >
        <div className="tour-dep-modal-head">
          <h2>Phân công &amp; Khách sạn — {tour.name}</h2>
          <button type="button" className="tour-dep-modal-close" onClick={onClose}>
            <FiX size={18} />
          </button>
        </div>

        {dsChuyen.length === 0 ? (
          <p className="tour-dep-empty">
            Tour này chưa có lịch khởi hành nào. Hãy bấm &quot;Sửa&quot; để thêm ngày khởi hành trước.
          </p>
        ) : (
          <div className="tour-dep-list">
            {dsChuyen.map((dep) => (
              <div key={dep.id} className="tour-dep-card">
                <div className="tour-dep-card-title">
                  Ngày khởi hành: {formatNgay(dep.date)}
                  <span className="tour-dep-seats">
                    ({dep.seats_booked ?? 0}/{dep.seats_total ?? 0} chỗ)
                  </span>
                </div>

                <DepartureMeetingEditor
                  tourId={tour.id}
                  dep={dep}
                  onSaved={onTourUpdated}
                />
                <DepartureStaffPanel maLkh={dep.id} />
                <DepartureHotelsPanel maLkh={dep.id} soDem={soDem} />
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default TourDepartureModal;
