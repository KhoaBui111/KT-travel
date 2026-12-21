import React, { useMemo, useState } from 'react';
import { FiX, FiPlus, FiTrash2, FiCalendar } from 'react-icons/fi';
import { updateTour, errorMessages } from '../../services/tourService';
import { formatNgay } from '../../utils/tripFormatters';
import { notify } from '../common/feedback';
import './TourDepartureModal.css';

const SO_CHUYEN_TOI_DA = 60;

// Cộng ngày trên chuỗi 'YYYY-MM-DD' (tính theo UTC để không lệch múi giờ)
const congNgay = (iso, soNgay) => {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + soNgay);
  return d.toISOString().slice(0, 10);
};

const homNay = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

// Khách chỉ đặt được chuyến khởi hành từ NGÀY MAI trở đi -> chuyến mới phải từ ngày mai
const ngayMai = () => congNgay(homNay(), 1);

/**
 * DepartureAddModal - Tách tour thành nhiều chuyến: thêm nhiều ngày khởi hành
 * cho cùng một tour (vd Nhật Bản đi 20, 21, 22, 23). Mỗi ngày là một chuyến riêng
 * có số chỗ, đơn đặt, nhân viên, khách sạn riêng. Giá = giá cơ bản của tour.
 */
const DepartureAddModal = ({ tour, onClose, onTourUpdated }) => {
  const [cach, setCach] = useState('khoang'); // 'khoang' | 'le'
  const [tuNgay, setTuNgay] = useState('');
  const [denNgay, setDenNgay] = useState('');
  const [cachNgay, setCachNgay] = useState(1);
  const [ngayLe, setNgayLe] = useState('');
  const [dsLe, setDsLe] = useState([]);
  const [soCho, setSoCho] = useState(20);
  const [saving, setSaving] = useState(false);

  const daCo = useMemo(
    () => new Set((tour?.departures || []).map((d) => d.date)),
    [tour]
  );

  // Danh sách ngày định thêm (đã bỏ ngày trùng với chuyến đang có)
  const { ngayMoi, trung, loi } = useMemo(() => {
    const tach = (ds) => ({
      ngayMoi: ds.filter((d) => !daCo.has(d)),
      trung: ds.filter((d) => daCo.has(d)),
    });
    if (cach === 'le') return { ...tach(dsLe), loi: '' };
    if (!tuNgay) return { ngayMoi: [], trung: [], loi: '' };
    if (tuNgay < ngayMai()) {
      return { ngayMoi: [], trung: [], loi: 'Ngày khởi hành phải từ ngày mai trở đi (khách không đặt được chuyến đi trong ngày).' };
    }
    const den = denNgay || tuNgay;
    if (den < tuNgay) return { ngayMoi: [], trung: [], loi: 'Ngày kết thúc phải sau ngày bắt đầu.' };
    const buoc = Math.max(1, Number(cachNgay) || 1);
    const ds = [];
    for (let d = tuNgay; d <= den; d = congNgay(d, buoc)) {
      if (ds.length >= SO_CHUYEN_TOI_DA) {
        return { ...tach(ds), loi: `Mỗi lần thêm tối đa ${SO_CHUYEN_TOI_DA} chuyến.` };
      }
      ds.push(d);
    }
    return { ...tach(ds), loi: '' };
  }, [cach, tuNgay, denNgay, cachNgay, dsLe, daCo]);

  if (!tour) return null;

  // Chọn ngày là thêm luôn vào danh sách (không cần bấm thêm nút)
  const themNgayLe = (ngay) => {
    if (!ngay) return;
    if (ngay < ngayMai()) {
      notify.error('Ngày khởi hành phải từ ngày mai trở đi (khách không đặt được chuyến đi trong ngày).');
      return;
    }
    setDsLe((prev) => (prev.includes(ngay) ? prev : [...prev, ngay].sort()));
    setNgayLe('');
  };

  const handleSave = async () => {
    const cho = Number(soCho);
    if (!Number.isInteger(cho) || cho < 1) {
      notify.error('Số chỗ mỗi chuyến phải là số nguyên lớn hơn 0.');
      return;
    }
    if (ngayMoi.length === 0) {
      notify.error('Chưa có ngày khởi hành mới nào để thêm.');
      return;
    }
    if (ngayMoi.some((d) => d < ngayMai())) {
      notify.error('Ngày khởi hành phải từ ngày mai trở đi.');
      return;
    }
    setSaving(true);
    try {
      const dates = [...daCo, ...ngayMoi].sort();
      const updated = await updateTour(tour.id, { dates, seats: cho });
      onTourUpdated(updated);
      notify.success(`Đã thêm ${ngayMoi.length} chuyến cho tour "${tour.name}".`);
      onClose();
    } catch (err) {
      notify.error(errorMessages(err).join('\n'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="tour-dep-modal-overlay" onMouseDown={onClose}>
      <div
        className="tour-dep-modal dep-add-modal"
        role="dialog"
        aria-modal="true"
        onMouseDown={(e) => e.stopPropagation()}
      >
        <div className="tour-dep-modal-head">
          <h2>Thêm chuyến — {tour.name}</h2>
          <button type="button" className="tour-dep-modal-close" onClick={onClose}>
            <FiX size={18} />
          </button>
        </div>

        <p className="dep-add-hint">
          Mỗi ngày khởi hành là một chuyến riêng (số chỗ, đơn đặt, nhân viên, khách sạn riêng),
          dùng chung lịch trình và giá cơ bản của tour. Đang có {daCo.size} chuyến.
        </p>

        <div className="dep-add-tabs">
          <button
            type="button"
            className={cach === 'khoang' ? 'active' : ''}
            onClick={() => setCach('khoang')}
          >
            Nhiều ngày liên tiếp
          </button>
          <button
            type="button"
            className={cach === 'le' ? 'active' : ''}
            onClick={() => setCach('le')}
          >
            Chọn từng ngày
          </button>
        </div>

        {cach === 'khoang' ? (
          <div className="dep-add-grid">
            <label>
              Từ ngày
              <input type="date" className="form-input" min={ngayMai()} value={tuNgay}
                onChange={(e) => setTuNgay(e.target.value)} />
            </label>
            <label>
              Đến ngày
              <input type="date" className="form-input" min={tuNgay || ngayMai()} value={denNgay}
                onChange={(e) => setDenNgay(e.target.value)} />
            </label>
            <label>
              Cách nhau (ngày)
              <input type="number" className="form-input" min={1} max={60} value={cachNgay}
                onChange={(e) => setCachNgay(e.target.value)} />
            </label>
          </div>
        ) : (
          <div className="dep-add-single">
            <input type="date" className="form-input" min={ngayMai()} value={ngayLe}
              onChange={(e) => setNgayLe(e.target.value)}
              onBlur={() => themNgayLe(ngayLe)}
              onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); themNgayLe(ngayLe); } }} />
            <button type="button" className="btn-meeting-save" onClick={() => themNgayLe(ngayLe)}>
              <FiPlus size={14} /> Thêm ngày
            </button>
          </div>
        )}

        <label className="dep-add-seats">
          Số chỗ mỗi chuyến
          <input type="number" className="form-input" min={1} value={soCho}
            onChange={(e) => setSoCho(e.target.value)} />
        </label>

        <div className="dep-add-preview">
          <div className="dep-add-preview-title">
            <FiCalendar size={14} /> Sẽ thêm {ngayMoi.length} chuyến
          </div>
          {loi && <p className="dep-add-error">{loi}</p>}
          {trung.length > 0 && (
            <p className="dep-add-error">
              Đã có chuyến, bỏ qua: {trung.map(formatNgay).join(', ')}
            </p>
          )}
          {ngayMoi.length === 0 && !loi && trung.length === 0 && (
            <p className="dep-add-empty">
              {cach === 'le'
                ? 'Chọn một ngày rồi bấm "Thêm ngày" (hoặc Enter) để đưa vào danh sách.'
                : 'Chọn ngày để xem trước các chuyến sẽ tạo.'}
            </p>
          )}
          <div className="dep-add-chips">
            {ngayMoi.map((d) => (
              <span key={d} className="dep-add-chip">
                {formatNgay(d)}
                {cach === 'le' && dsLe.includes(d) && (
                  <button type="button" aria-label={`Bỏ ngày ${formatNgay(d)}`}
                    onClick={() => setDsLe((prev) => prev.filter((x) => x !== d))}>
                    <FiTrash2 size={12} />
                  </button>
                )}
              </span>
            ))}
          </div>
        </div>

        <div className="dep-add-actions">
          <button type="button" className="btn-meeting-cancel" onClick={onClose} disabled={saving}>
            Huỷ
          </button>
          <button type="button" className="btn-meeting-save" onClick={handleSave}
            disabled={saving || ngayMoi.length === 0}>
            <FiPlus size={14} /> {saving ? 'Đang lưu...' : `Tạo ${ngayMoi.length} chuyến`}
          </button>
        </div>
      </div>
    </div>
  );
};

export default DepartureAddModal;
