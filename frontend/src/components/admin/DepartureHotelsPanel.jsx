import React, { useEffect, useState } from 'react';
import { FiPlus, FiTrash2, FiSave } from 'react-icons/fi';
import { getDepartureHotels, saveDepartureHotels } from '../../services/staffService';
import { notify } from '../common/feedback';
import './DepartureHotelsPanel.css';

const EMPTY_HOTEL = {
  ten_khach_san: '',
  dia_chi: '',
  so_dien_thoai: '',
  ghi_chu: '',
};

const toEditableRow = (row, fallbackNight = 1) => ({
  dem_thu: row?.dem_thu ?? fallbackNight,
  ten_khach_san: row?.ten_khach_san || '',
  dia_chi: row?.dia_chi || '',
  so_dien_thoai: row?.so_dien_thoai || '',
  ghi_chu: row?.ghi_chu || '',
});

const findMissingNight = (rows, soDem) => {
  const used = new Set(rows.map((r) => Number(r.dem_thu)));
  if (typeof soDem === 'number' && soDem > 0) {
    for (let n = 1; n <= soDem; n += 1) {
      if (!used.has(n)) return n;
    }
    return null;
  }
  return rows.reduce((m, r) => Math.max(m, Number(r.dem_thu) || 0), 0) + 1;
};

const isAllSameHotel = (rows, soDem) => {
  if (!soDem || soDem <= 0 || rows.length !== soDem) return false;
  const nights = new Set(rows.map((r) => Number(r.dem_thu)));
  for (let n = 1; n <= soDem; n += 1) {
    if (!nights.has(n)) return false;
  }
  const firstName = (rows[0]?.ten_khach_san || '').trim();
  const firstAddr = (rows[0]?.dia_chi || '').trim();
  if (!firstName || !firstAddr) return false;
  return rows.every(
    (r) =>
      (r.ten_khach_san || '').trim() === firstName &&
      (r.dia_chi || '').trim() === firstAddr
  );
};

const buildHotelState = (list, soDem) => {
  const editable = (list || [])
    .map((item, idx) => toEditableRow(item, idx + 1))
    .sort((a, b) => Number(a.dem_thu) - Number(b.dem_thu));
  const firstForm = editable[0]
    ? {
        ten_khach_san: editable[0].ten_khach_san,
        dia_chi: editable[0].dia_chi,
        so_dien_thoai: editable[0].so_dien_thoai,
        ghi_chu: editable[0].ghi_chu,
      }
    : EMPTY_HOTEL;
  return {
    editable,
    isSingle: isAllSameHotel(editable, soDem),
    firstForm,
  };
};

/**
 * DepartureHotelsPanel - Quản lý danh sách khách sạn từng đêm cho 1 lịch khởi hành (maLkh).
 * - GET /api/tours/departures/<ma_lkh>/hotels/
 * - PUT /api/tours/departures/<ma_lkh>/hotels/ (lưu toàn bộ danh sách)
 */
const DepartureHotelsPanel = ({ maLkh, soDem = null }) => {
  const [rows, setRows] = useState([]);
  const [singleHotel, setSingleHotel] = useState(false);
  const [singleForm, setSingleForm] = useState(EMPTY_HOTEL);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const applyLoadedList = (list) => {
    const next = buildHotelState(list, soDem);
    setRows(next.editable);
    setSingleHotel(next.isSingle);
    setSingleForm(next.firstForm);
  };

  useEffect(() => {
    if (!maLkh || soDem === 0) {
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    setError('');

    getDepartureHotels(maLkh)
      .then((list) => {
        if (!active) return;
        const next = buildHotelState(list, soDem);
        setRows(next.editable);
        setSingleHotel(next.isSingle);
        setSingleForm(next.firstForm);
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
  }, [maLkh, soDem]);

  if (soDem === 0) {
    return (
      <div className="dep-hotels-panel">
        <p className="dep-hotels-empty" style={{ margin: 0 }}>
          Tour trong ngày – không lưu trú
        </p>
      </div>
    );
  }

  const nextMissingNight = findMissingNight(rows, soDem);
  const allNightsFilled = typeof soDem === 'number' && soDem > 0 && nextMissingNight === null;

  const handleToggleSingle = (checked) => {
    setSingleHotel(checked);
    if (checked) {
      if (!singleForm.ten_khach_san && !singleForm.dia_chi && rows[0]) {
        setSingleForm({
          ten_khach_san: rows[0].ten_khach_san,
          dia_chi: rows[0].dia_chi,
          so_dien_thoai: rows[0].so_dien_thoai,
          ghi_chu: rows[0].ghi_chu,
        });
      }
    } else if (rows.length === 0 && (singleForm.ten_khach_san || singleForm.dia_chi)) {
      const count = soDem && soDem > 0 ? soDem : 1;
      setRows(
        Array.from({ length: count }, (_, idx) =>
          toEditableRow({ ...singleForm, dem_thu: idx + 1 }, idx + 1)
        )
      );
    }
  };

  const handleAddRow = () => {
    if (nextMissingNight === null) return;
    setRows((prev) =>
      [...prev, toEditableRow({}, nextMissingNight)].sort(
        (a, b) => Number(a.dem_thu) - Number(b.dem_thu)
      )
    );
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

    const payload = singleHotel
      ? Array.from({ length: soDem && soDem > 0 ? soDem : 1 }, (_, idx) => ({
          dem_thu: idx + 1,
          ten_khach_san: (singleForm.ten_khach_san || '').trim(),
          dia_chi: (singleForm.dia_chi || '').trim(),
          so_dien_thoai: (singleForm.so_dien_thoai || '').trim() || null,
          ghi_chu: (singleForm.ghi_chu || '').trim() || null,
        }))
      : rows.map((r) => ({
          dem_thu: r.dem_thu === '' ? '' : Number(r.dem_thu),
          ten_khach_san: (r.ten_khach_san || '').trim(),
          dia_chi: (r.dia_chi || '').trim(),
          so_dien_thoai: (r.so_dien_thoai || '').trim() || null,
          ghi_chu: (r.ghi_chu || '').trim() || null,
        }));

    try {
      const saved = await saveDepartureHotels(maLkh, payload);
      applyLoadedList(saved);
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
        <div className="dep-hotels-title-wrap">
          <span className="dep-hotels-title">Khách sạn lưu trú theo từng đêm</span>
          {soDem > 0 && <span className="dep-hotels-hint">Tour có {soDem} đêm</span>}
        </div>
        <div className="dep-hotels-head-actions">
          {soDem > 0 && (
            <label className="dep-hotels-toggle">
              <input
                type="checkbox"
                checked={singleHotel}
                onChange={(e) => handleToggleSingle(e.target.checked)}
                disabled={saving}
              />
              <span>Ở 1 khách sạn suốt chuyến</span>
            </label>
          )}
          {!singleHotel && (
            <button
              type="button"
              className="btn-hotels-add"
              onClick={handleAddRow}
              disabled={saving || allNightsFilled}
            >
              <FiPlus size={14} /> Thêm đêm
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="dep-hotels-error" role="alert">
          {error}
        </div>
      )}

      {singleHotel ? (
        <div className="dep-hotel-row">
          <div className="dep-hotel-grid dep-hotel-single-grid">
            <div className="dep-hotel-field">
              <label>Tên khách sạn</label>
              <input
                type="text"
                className="form-input"
                placeholder="VD: Khách sạn Mường Thanh"
                value={singleForm.ten_khach_san}
                onChange={(e) =>
                  setSingleForm((prev) => ({ ...prev, ten_khach_san: e.target.value }))
                }
                disabled={saving}
              />
            </div>

            <div className="dep-hotel-field">
              <label>Địa chỉ</label>
              <input
                type="text"
                className="form-input"
                placeholder="VD: 42 Phan Bội Châu, Đà Lạt"
                value={singleForm.dia_chi}
                onChange={(e) =>
                  setSingleForm((prev) => ({ ...prev, dia_chi: e.target.value }))
                }
                disabled={saving}
              />
            </div>

            <div className="dep-hotel-field">
              <label>SĐT (tuỳ chọn)</label>
              <input
                type="tel"
                className="form-input"
                placeholder="VD: 0263 382 1234"
                value={singleForm.so_dien_thoai}
                onChange={(e) =>
                  setSingleForm((prev) => ({ ...prev, so_dien_thoai: e.target.value }))
                }
                disabled={saving}
              />
            </div>

            <div className="dep-hotel-field">
              <label>Ghi chú (tuỳ chọn)</label>
              <input
                type="text"
                className="form-input"
                placeholder="HDV làm thủ tục nhận phòng cho đoàn"
                value={singleForm.ghi_chu}
                onChange={(e) =>
                  setSingleForm((prev) => ({ ...prev, ghi_chu: e.target.value }))
                }
                disabled={saving}
              />
            </div>
          </div>
        </div>
      ) : rows.length === 0 ? (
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
                    min={1}
                    max={soDem > 0 ? soDem : undefined}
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
