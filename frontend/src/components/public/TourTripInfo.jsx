import React, { useState, useEffect } from 'react';
import { FiChevronDown, FiCheck, FiX, FiAlertCircle } from 'react-icons/fi';
import { MdRestaurant } from 'react-icons/md';
import { chuanHoaLichTrinh, tachDong } from '../../utils/tripFormatters';
import './TourTripInfo.css';

/**
 * TourTripInfo - Hiển thị thông tin chi tiết chuyến đi trên TourDetailPage:
 * - Lịch trình từng ngày dạng accordion (có bữa ăn)
 * - Bao gồm / Không bao gồm (2 cột)
 * - Cần mang theo (danh sách dấu ✓)
 * - Lưu ý
 * Tự ẩn các khối khi dữ liệu rỗng (an toàn khi API chưa trả đủ trường).
 */
const TourTripInfo = ({ tour }) => {
  const itinerary = chuanHoaLichTrinh(tour?.itinerary);
  const includes = tachDong(tour?.includes);
  const excludes = tachDong(tour?.excludes);
  const whatToBring = tachDong(tour?.what_to_bring);
  const notes = tachDong(tour?.notes);

  const [openDays, setOpenDays] = useState([]);
  const firstDay = itinerary[0]?.day;

  // Khi đổi tour, mặc định mở Ngày 1 (nếu có lịch trình)
  useEffect(() => {
    setOpenDays(firstDay !== undefined ? [firstDay] : []);
  }, [tour?.id, firstDay]);

  const toggleDay = (day) => {
    setOpenDays((prev) =>
      prev.includes(day) ? prev.filter((d) => d !== day) : [...prev, day]
    );
  };

  const allOpened = itinerary.length > 0 && openDays.length === itinerary.length;
  const toggleAll = () => {
    setOpenDays(allOpened ? [] : itinerary.map((item) => item.day));
  };

  return (
    <>
      {/* Lịch trình từng ngày (Accordion) */}
      {itinerary.length > 0 && (
        <div className="tour-description-section">
          <div className="trip-section-header">
            <h2 className="tour-desc-heading" style={{ marginBottom: 0 }}>
              Lịch trình chi tiết
            </h2>
            {itinerary.length > 1 && (
              <button
                type="button"
                className="itinerary-toggle-all"
                onClick={toggleAll}
              >
                {allOpened ? 'Thu gọn tất cả' : 'Mở tất cả'}
              </button>
            )}
          </div>

          <div className="itinerary-accordion">
            {itinerary.map((item) => {
              const isOpen = openDays.includes(item.day);
              return (
                <div
                  key={item.day}
                  className={`itinerary-item ${isOpen ? 'is-open' : ''}`}
                >
                  <button
                    type="button"
                    className="itinerary-trigger"
                    onClick={() => toggleDay(item.day)}
                    aria-expanded={isOpen}
                  >
                    <div className="itinerary-trigger-main">
                      <span className="itinerary-day-badge">Ngày {item.day}</span>
                      <span className="itinerary-title">
                        {item.title || `Chương trình ngày ${item.day}`}
                      </span>
                    </div>
                    <div className="itinerary-trigger-meta">
                      {item.meals && (
                        <span className="itinerary-meals-tag">
                          <MdRestaurant size={14} />
                          {item.meals}
                        </span>
                      )}
                      <FiChevronDown className="itinerary-chevron" />
                    </div>
                  </button>

                  {isOpen && (
                    <div className="itinerary-body">
                      {item.content ? (
                        <p className="itinerary-content">{item.content}</p>
                      ) : (
                        <p className="itinerary-content itinerary-content-empty">
                          Chi tiết hoạt động ngày {item.day} đang được cập nhật.
                        </p>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Bao gồm / Không bao gồm (2 cột) */}
      {(includes.length > 0 || excludes.length > 0) && (
        <div className="tour-description-section">
          <h2 className="tour-desc-heading">Dịch vụ bao gồm &amp; không bao gồm</h2>
          <div
            className={`trip-inc-exc-grid ${
              includes.length > 0 && excludes.length > 0 ? 'two-cols' : 'one-col'
            }`}
          >
            {includes.length > 0 && (
              <div className="trip-inc-card is-included">
                <h3 className="trip-sub-title">
                  <FiCheck className="trip-sub-icon ok" /> Giá tour bao gồm
                </h3>
                <ul className="trip-check-list">
                  {includes.map((line, idx) => (
                    <li key={idx}>
                      <FiCheck className="trip-list-icon ok" />
                      <span>{line}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {excludes.length > 0 && (
              <div className="trip-inc-card is-excluded">
                <h3 className="trip-sub-title">
                  <FiX className="trip-sub-icon no" /> Không bao gồm
                </h3>
                <ul className="trip-check-list">
                  {excludes.map((line, idx) => (
                    <li key={idx}>
                      <FiX className="trip-list-icon no" />
                      <span>{line}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Cần mang theo */}
      {whatToBring.length > 0 && (
        <div className="tour-description-section">
          <h2 className="tour-desc-heading">Cần mang theo</h2>
          <ul className="trip-bring-list">
            {whatToBring.map((line, idx) => (
              <li key={idx} className="trip-bring-item">
                <FiCheck className="trip-bring-icon" />
                <span>{line}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Lưu ý */}
      {notes.length > 0 && (
        <div className="tour-description-section trip-notes-section">
          <h2 className="tour-desc-heading">Lưu ý quan trọng</h2>
          <ul className="trip-notes-list">
            {notes.map((line, idx) => (
              <li key={idx} className="trip-note-item">
                <FiAlertCircle className="trip-note-icon" />
                <span>{line}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
};

export default TourTripInfo;
