import React, { useEffect, useState } from 'react';
import { FiPlus, FiTrash2, FiSave } from 'react-icons/fi';
import { getDepartureHotels, saveDepartureHotels } from '../../services/staffService';
import { notify } from '../common/feedback';
import './DepartureHotelsPanel.css';

const toEditableRow = (row, fallbackNight = 1) => ({
  dem_thu: row?.dem_thu ?? fallbackNight,
  ten_khach_san: row?.ten_khach_san || '',
  dia_chi: row?.dia_chi || '',
  so_dien_thoai: row?.so_dien_thoai || '',
  ghi_chu: row?.ghi_chu || '',
});

/**
 * DepartureHotelsPanel - Quản lý danh sách khách sạn từng đêm cho 1 lịch khởi hành (maLkh).
 * - GET /api/tours/departures/<ma_lkh>/hotels/
 * - PUT /api/tours/departures/<ma_lkh>/hotels/ (lưu toàn bộ danh sách)
 */
const DepartureHotelsPanel = ({ maLkh }) => {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!maLkh) return;
    let active = true;
    setLoading(true);
    setError('');

    getDepartureHotels(maLkh)
      .then((list) => {
        if (!active) return;
        setRows((list || []).map((item, idx) => toEditableRow(item, idx + 1)));
      })
      .catch((err) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [maLkh]);

  const handleAddRow = () => {
    const maxNight = rows.reduce((m, r) => Math.max(m, Number(r.dem_thu) || 0), 0);
    setRows((prev) => [...prev, toEditableRow({}, maxNight + 1)]);
  };

  const handleRemoveRow = (index) => {
    setRows((prev) => prev.filter((_, idx) => idx !== index));
  };

  const handleFieldChange = (index, field, value) => {
    setRows((prev) =>
      prev.map((row, idx) => (idx === index ? { ...row, [field]: value } : row))
    );
  };

  const handleSave = async () => {
    setSaving(true);
    setError('');
    const payload = rows.map((r) => ({
      dem_thu: r.dem_thu === '' ? '' : Number(r.dem_thu),
      ten_khach_san: (r.ten_khach_san || '').trim(),
      dia_chi: (r.dia_chi || '').trim(),
      so_dien_thoai: (r.so_dien_thoai || '').trim() || null,
      ghi_chu: (r.ghi_chu || '').trim() || null,
    }));

    try {
      const saved = await saveDepartureHotels(maLkh, payload);
      setRows((saved || []).map((item, idx) => toEditableRow(item, idx + 1)));
      notify.success('Đã lưu thông tin khách sạn.');
    } catch (err) {
      setError(err.message);
      notify.error(err.message);
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <p className="dep-hotels-loading">Đang tải thông tin khách sạn...</p>;
  }

  return (
    <div className="dep-hotels-panel">
      <div className="dep-hotels-head">
        <span className="dep-hotels-title">Khách sạn lưu trú theo từng đêm</span>
        <button
          type="button"
          className="btn-hotels-add"
          onClick={handleAddRow}
          disabled={saving}
        >
          <FiPlus size={14} /> Thêm đêm
        </button>
      </div>

      {error && (
        <div className="dep-hotels-error" role="alert">
          {error}
        </div>
      )}

      {rows.length === 0 ? (
        <p className="dep-hotels-empty">
          Chưa có khách sạn nào. Bấm &quot;Thêm đêm&quot; để nhập thông tin khách sạn.
        </p>
      ) : (
        <div className="dep-hotels-list">
          {rows.map((row, idx) => (
            <div key={idx} className="dep-hotel-row">
              <div className="dep-hotel-grid">
                <div className="dep-hotel-field dep-hotel-night">
                  <label>Đêm thứ</label>
                  <input
                    type="number"
                    min="1"
                    className="form-input"
                    value={row.dem_thu}
                    onChange={(e) => handleFieldChange(idx, 'dem_thu', e.target.value)}
                    disabled={saving}
                  />
                </div>

                <div className="dep-hotel-field">
                  <label>Tên khách sạn</label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="VD: Khách sạn Mường Thanh"
                    value={row.ten_khach_san}
                    onChange={(e) => handleFieldChange(idx, 'ten_khach_san', e.target.value)}
                    disabled={saving}
                  />
                </div>

                <div className="dep-hotel-field">
                  <label>Địa chỉ</label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="VD: 42 Phan Bội Châu, Đà Lạt"
                    value={row.dia_chi}
                    onChange={(e) => handleFieldChange(idx, 'dia_chi', e.target.value)}
                    disabled={saving}
                  />
                </div>

                <div className="dep-hotel-field">
                  <label>SĐT (tuỳ chọn)</label>
                  <input
                    type="tel"
                    className="form-input"
                    placeholder="VD: 0263 382 1234"
                    value={row.so_dien_thoai}
                    onChange={(e) => handleFieldChange(idx, 'so_dien_thoai', e.target.value)}
                    disabled={saving}
                  />
                </div>

                <div className="dep-hotel-field dep-hotel-note">
                  <label>Ghi chú (tuỳ chọn)</label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="HDV làm thủ tục nhận phòng cho đoàn"
                    value={row.ghi_chu}
                    onChange={(e) => handleFieldChange(idx, 'ghi_chu', e.target.value)}
                    disabled={saving}
                  />
                </div>
              </div>

              <button
                type="button"
                className="btn-hotel-remove"
                onClick={() => handleRemoveRow(idx)}
                disabled={saving}
                title="Xoá đêm này"
              >
                <FiTrash2 size={15} />
              </button>
            </div>
          ))}
        </div>
      )}

      <div className="dep-hotels-footer">
        <button
          type="button"
          className="btn-hotels-save"
          onClick={handleSave}
          disabled={saving}
        >
          <FiSave size={15} />
          <span>{saving ? 'Đang lưu...' : 'Lưu khách sạn'}</span>
        </button>
      </div>
    </div>
  );
};

export default DepartureHotelsPanel;
