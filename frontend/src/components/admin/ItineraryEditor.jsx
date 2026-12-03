import React from 'react';
import { FiPlus, FiTrash2, FiArrowUp, FiArrowDown } from 'react-icons/fi';
import './ItineraryEditor.css';

/**
 * ItineraryEditor - Bộ soạn lịch trình từng ngày cho AddTourPage
 * Hỗ trợ: thêm ngày, xoá ngày, đổi thứ tự / sắp theo số ngày.
 */
const ItineraryEditor = ({ items, onChange }) => {
  const handleAdd = () => {
    const maxDay = items.reduce((m, item) => Math.max(m, Number(item.day) || 0), 0);
    onChange([
      ...items,
      { day: maxDay + 1, title: '', meals: '', content: '' },
    ]);
  };

  const handleRemove = (index) => {
    onChange(items.filter((_, idx) => idx !== index));
  };

  const handleUpdate = (index, field, value) => {
    onChange(
      items.map((item, idx) => (idx === index ? { ...item, [field]: value } : item))
    );
  };

  // Đổi chỗ 2 ngày liền kề và gán lại số ngày nếu đang đánh số liên tiếp
  const handleMove = (index, delta) => {
    const target = index + delta;
    if (target < 0 || target >= items.length) return;
    const next = [...items];
    const [moved] = next.splice(index, 1);
    next.splice(target, 0, moved);
    onChange(next.map((item, idx) => ({ ...item, day: idx + 1 })));
  };

  const handleSortByDay = () => {
    const sorted = [...items].sort((a, b) => (Number(a.day) || 0) - (Number(b.day) || 0));
    onChange(sorted);
  };

  return (
    <div className="itinerary-editor">
      <div className="itinerary-editor-head">
        <span className="itinerary-editor-count">
          {items.length > 0 ? `Đã có ${items.length} ngày lịch trình` : 'Chưa có lịch trình từng ngày'}
        </span>
        <div className="itinerary-editor-actions">
          {items.length > 1 && (
            <button
              type="button"
              className="btn-itinerary-secondary"
              onClick={handleSortByDay}
              title="Sắp xếp tăng dần theo số ngày"
            >
              Sắp theo ngày
            </button>
          )}
          <button type="button" className="btn-inline-add" onClick={handleAdd}>
            <FiPlus size={16} /> Thêm ngày
          </button>
        </div>
      </div>

      {items.length > 0 && (
        <div className="itinerary-editor-list">
          {items.map((item, idx) => (
            <div key={idx} className="itinerary-editor-card">
              <div className="itinerary-card-top">
                <div className="itinerary-day-field">
                  <label>Ngày</label>
                  <input
                    type="number"
                    min="1"
                    value={item.day}
                    onChange={(e) => handleUpdate(idx, 'day', e.target.value)}
                    className="form-input itinerary-day-input"
                    required
                  />
                </div>

                <div className="itinerary-title-field">
                  <label>Tiêu đề ngày</label>
                  <input
                    type="text"
                    value={item.title}
                    onChange={(e) => handleUpdate(idx, 'title', e.target.value)}
                    placeholder="VD: TP.HCM – Đà Nẵng – Hội An"
                    className="form-input"
                    required
                  />
                </div>

                <div className="itinerary-meals-field">
                  <label>Bữa ăn</label>
                  <input
                    type="text"
                    value={item.meals}
                    onChange={(e) => handleUpdate(idx, 'meals', e.target.value)}
                    placeholder="VD: Sáng, Trưa, Tối"
                    className="form-input"
                  />
                </div>

                <div className="itinerary-card-controls">
                  <button
                    type="button"
                    className="btn-itinerary-icon"
                    onClick={() => handleMove(idx, -1)}
                    disabled={idx === 0}
                    title="Chuyển lên trước"
                  >
                    <FiArrowUp size={15} />
                  </button>
                  <button
                    type="button"
                    className="btn-itinerary-icon"
                    onClick={() => handleMove(idx, 1)}
                    disabled={idx === items.length - 1}
                    title="Chuyển xuống sau"
                  >
                    <FiArrowDown size={15} />
                  </button>
                  <button
                    type="button"
                    className="btn-itinerary-icon is-danger"
                    onClick={() => handleRemove(idx)}
                    title="Xoá ngày này"
                  >
                    <FiTrash2 size={15} />
                  </button>
                </div>
              </div>

              <div className="itinerary-content-field">
                <textarea
                  rows={3}
                  value={item.content}
                  onChange={(e) => handleUpdate(idx, 'content', e.target.value)}
                  placeholder="Mô tả chi tiết hoạt động trong ngày..."
                  className="form-textarea"
                  style={{ minHeight: 76 }}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default ItineraryEditor;
