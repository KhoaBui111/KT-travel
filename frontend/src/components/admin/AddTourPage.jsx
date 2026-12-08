import React, { useState, useEffect, useRef } from 'react';
import Sidebar from '../common/Sidebar';
import { useNavigate, useParams } from 'react-router-dom';
import { FiUpload, FiX, FiPlus } from 'react-icons/fi';
import { getTour, createTour, updateTour, errorMessages } from '../../services/tourService';
import { getStaffList } from '../../services/staffService';
import { chuanHoaLichTrinh, formatGio, parseSoDem } from '../../utils/tripFormatters';
import { notify } from '../common/feedback';
import ItineraryEditor from './ItineraryEditor';
import DepartureListEditor from './DepartureListEditor';
import './AddTourPage.css';

const AIRLINE_OPTIONS = [
  'Vietnam Airlines', 'Vietjet Air', 'Bamboo Airways', 'Vietravel Airlines',
  'Korean Air', 'Japan Airlines', 'Xe limousine', 'Xe khách', 'Tàu hoả',
];
const MAX_IMAGES = 10;

const compressImage = (file, maxSize = 1280, quality = 0.8) =>
  new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = reject;
    reader.onload = () => {
      const img = new Image();
      img.onerror = reject;
      img.onload = () => {
        const scale = Math.min(1, maxSize / Math.max(img.width, img.height));
        const canvas = document.createElement('canvas');
        canvas.width = Math.round(img.width * scale);
        canvas.height = Math.round(img.height * scale);
        canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
        resolve(canvas.toDataURL('image/jpeg', quality));
      };
      img.src = reader.result;
    };
    reader.readAsDataURL(file);
  });

const AddTourPage = ({ isEdit = false }) => {
  const navigate = useNavigate();
  const { id } = useParams();
  const isEditMode = isEdit || Boolean(id);
  const fileInputRef = useRef(null);

  const [formData, setFormData] = useState({
    name: '',
    description: '',
    highlights: '',
    includes: '',
    excludes: '',
    what_to_bring: '',
    notes: '',
    itinerary: [],
    gallery: [],
    departures: [], // [{ id?, date, meeting_time, meeting_point, seats_total?, seats_booked? }]
    seats: '',
    duration: '',
    airline: '',
    departure: '',
    destination: '',
    loai: 'trong-nuoc',
    country: '',
    price: '',
  });
  const [newDate, setNewDate] = useState('');
  const [imageUrl, setImageUrl] = useState('');
  const [errors, setErrors] = useState([]);
  const [saving, setSaving] = useState(false);
  const [processingImages, setProcessingImages] = useState(false);
  const [staffList, setStaffList] = useState(null);

  useEffect(() => {
    if (isEditMode) {
      getStaffList().then(setStaffList).catch(() => setStaffList([]));
    }
  }, [isEditMode]);

  useEffect(() => {
    if (!id) return;
    getTour(id)
      .then((tour) => {
        const depsFromApi = Array.isArray(tour.departures) && tour.departures.length > 0
          ? tour.departures.map((d) => ({
              id: d.id,
              date: d.date,
              meeting_time: formatGio(d.meeting_time),
              meeting_point: d.meeting_point || '',
              seats_total: d.seats_total,
              seats_booked: d.seats_booked,
            }))
          : (tour.dates || []).map((date) => ({
              date,
              meeting_time: '',
              meeting_point: '',
            }));

        setFormData({
          name: tour.name || '',
          description: tour.description || '',
          highlights: (tour.highlights || []).join('\n'),
          includes: tour.includes || '',
          excludes: tour.excludes || '',
          what_to_bring: tour.what_to_bring || '',
          notes: tour.notes || '',
          itinerary: chuanHoaLichTrinh(tour.itinerary),
          gallery: tour.gallery || [],
          departures: depsFromApi,
          duration: tour.duration || '',
          airline: tour.airline || '',
          departure: tour.departure || '',
          destination: tour.destination || '',
          loai: (tour.country || 'Việt Nam') === 'Việt Nam' ? 'trong-nuoc' : 'ngoai-nuoc',
          country: (tour.country || 'Việt Nam') === 'Việt Nam' ? '' : tour.country,
          price: tour.price ? String(tour.price) : '',
          seats: '',
        });
      })
      .catch((err) => setErrors(errorMessages(err)));
  }, [id]);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
  };

  /* ---------- Hình ảnh ---------- */
  const addImageFiles = async (fileList) => {
    const files = Array.from(fileList).filter((f) => f.type.startsWith('image/'));
    if (files.length === 0) return;
    const room = MAX_IMAGES - formData.gallery.length;
    if (room <= 0) {
      notify.info(`Tối đa ${MAX_IMAGES} ảnh.`);
      return;
    }
    setProcessingImages(true);
    try {
      const images = await Promise.all(files.slice(0, room).map((f) => compressImage(f)));
      setFormData((prev) => ({
        ...prev,
        gallery: [...prev.gallery, ...images].slice(0, MAX_IMAGES),
      }));
      if (files.length > room) notify.info(`Chỉ thêm được ${room} ảnh (tối đa ${MAX_IMAGES} ảnh).`);
    } catch {
      notify.error('Không đọc được file ảnh.');
    } finally {
      setProcessingImages(false);
    }
  };

  const handleFileChange = (e) => {
    addImageFiles(e.target.files);
    e.target.value = '';
  };

  const handleDrop = (e) => {
    e.preventDefault();
    addImageFiles(e.dataTransfer.files);
  };

  const handleAddImageUrl = () => {
    const url = imageUrl.trim();
    if (!url) return;
    if (!/^https?:\/\//i.test(url)) {
      notify.error('Link ảnh phải bắt đầu bằng http:// hoặc https://');
      return;
    }
    if (formData.gallery.length >= MAX_IMAGES) {
      notify.info(`Tối đa ${MAX_IMAGES} ảnh.`);
      return;
    }
    setFormData((prev) => ({ ...prev, gallery: [...prev.gallery, url] }));
    setImageUrl('');
  };

  const handleRemoveImage = (index) => {
    setFormData((prev) => ({
      ...prev,
      gallery: prev.gallery.filter((_, i) => i !== index),
    }));
  };

  const handleMakeCover = (index) => {
    setFormData((prev) => {
      const gallery = [...prev.gallery];
      const [img] = gallery.splice(index, 1);
      return { ...prev, gallery: [img, ...gallery] };
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    // Kiểm tra trùng / sai số ngày lịch trình
    const seenDays = new Set();
    const cleanedItinerary = [];
    for (const item of formData.itinerary) {
      const dayNum = Number(item.day);
      if (!Number.isInteger(dayNum) || dayNum < 1) {
        notify.error('Số ngày trong lịch trình phải là số nguyên >= 1.');
        return;
      }
      if (seenDays.has(dayNum)) {
        notify.error(`Lịch trình đang bị trùng Ngày ${dayNum}. Vui lòng kiểm tra lại.`);
        return;
      }
      seenDays.add(dayNum);
      cleanedItinerary.push({
        day: dayNum,
        title: (item.title || '').trim(),
        content: (item.content || '').trim(),
        meals: (item.meals || '').trim(),
      });
    }
    cleanedItinerary.sort((a, b) => a.day - b.day);

    // Nếu người dùng đã chọn newDate nhưng chưa bấm "Thêm ngày" -> tự gộp vào
    const finalDepartures =
      newDate && !formData.departures.some((d) => d.date === newDate)
        ? [...formData.departures, { date: newDate, meeting_time: '', meeting_point: '' }].sort(
            (a, b) => a.date.localeCompare(b.date)
          )
        : formData.departures;

    const payload = {
      name: formData.name,
      price: Number(formData.price),
      duration: formData.duration,
      departure: formData.departure,
      destination: formData.destination.trim(),
      country: formData.loai === 'trong-nuoc' ? 'Việt Nam' : formData.country.trim(),
      airline: formData.airline,
      description: formData.description,
      highlights: formData.highlights.split('\n').map((s) => s.trim()).filter(Boolean),
      includes: formData.includes,
      excludes: formData.excludes,
      what_to_bring: formData.what_to_bring,
      notes: formData.notes,
      itinerary: cleanedItinerary,
      dates: finalDepartures.map((d) => d.date),
      departures: finalDepartures.map((d) => ({
        ...(d.id ? { id: d.id } : {}),
        date: d.date,
        meeting_time: formatGio(d.meeting_time) || null,
        meeting_point: d.meeting_point?.trim() || null,
      })),
      ...(formData.seats ? { seats: Number(formData.seats) } : {}),
      gallery: formData.gallery,
    };

    setSaving(true);
    setErrors([]);
    try {
      if (isEditMode) {
        await updateTour(id, payload);
      } else {
        await createTour(payload);
      }
      notify.success(isEditMode ? 'Cập nhật tour thành công!' : 'Thêm tour thành công!');
      navigate('/admin/tours');
    } catch (err) {
      const msgs = errorMessages(err);
      setErrors(msgs);
      notify.error('Lưu tour không thành công:\n' + msgs.join('\n'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="admin-layout">
      <Sidebar />
      <main className="admin-main">
        <h1 className="page-title">{isEditMode ? 'Chỉnh sửa tour du lịch' : 'Thêm tour du lịch'}</h1>

        {errors.length > 0 && (
          <div style={{ color: 'red', marginBottom: 16 }}>
            {errors.map((msg) => (
              <p key={msg}>⚠️ {msg}</p>
            ))}
          </div>
        )}

        <form className="add-tour-form" onSubmit={handleSubmit}>
          {/* Tên tour */}
          <div className="form-group">
            <label className="form-label">Tên tour</label>
            <input
              type="text"
              name="name"
              value={formData.name}
              onChange={handleChange}
              placeholder="Nhập tên tour du lịch"
              className="form-input"
              required
            />
          </div>

          {/* Điểm đến + Loại tour */}
          <div className="form-row">
            <div className="form-group">
              <label className="form-label">Điểm đến</label>
              <input
                type="text"
                name="destination"
                value={formData.destination}
                onChange={handleChange}
                placeholder={formData.loai === 'trong-nuoc' ? 'VD: Hà Giang, Phú Quốc' : 'VD: Tokyo, Seoul'}
                className="form-input"
                required
              />
              <p className="field-hint">Hiện ở menu, "Điểm đến phổ biến" và dùng để tìm kiếm.</p>
            </div>
            <div className="form-group">
              <label className="form-label">Loại tour</label>
              <select name="loai" value={formData.loai} onChange={handleChange} className="form-select">
                <option value="trong-nuoc">Tour trong nước (Việt Nam)</option>
                <option value="ngoai-nuoc">Tour ngoài nước</option>
              </select>
              {formData.loai === 'ngoai-nuoc' && (
                <input
                  type="text"
                  name="country"
                  value={formData.country}
                  onChange={handleChange}
                  placeholder="Quốc gia, VD: Nhật Bản"
                  className="form-input"
                  style={{ marginTop: 8 }}
                  required
                />
              )}
            </div>
          </div>

          {/* Mô tả tổng quan */}
          <div className="form-group">
            <label className="form-label">Mô tả tổng quan</label>
            <textarea
              name="description"
              value={formData.description}
              onChange={handleChange}
              placeholder="Giới thiệu chung về hành trình, điểm hấp dẫn..."
              className="form-textarea"
              rows={5}
            />
          </div>

          {/* Bộ soạn lịch trình từng ngày */}
          <div className="form-group">
            <label className="form-label">Lịch trình từng ngày</label>
            <ItineraryEditor
              items={formData.itinerary}
              onChange={(next) => setFormData((prev) => ({ ...prev, itinerary: next }))}
            />
          </div>

          {/* Điểm nổi bật */}
          <div className="form-group">
            <label className="form-label">Điểm nổi bật (mỗi dòng một ý)</label>
            <textarea
              name="highlights"
              value={formData.highlights}
              onChange={handleChange}
              placeholder={'Tham quan tháp Eiffel\nDu thuyền trên sông Seine'}
              className="form-textarea"
              rows={4}
            />
          </div>

          {/* Bao gồm / Không bao gồm */}
          <div className="form-row">
            <div className="form-group">
              <label className="form-label">Bao gồm (mỗi dòng một ý)</label>
              <textarea
                name="includes"
                value={formData.includes}
                onChange={handleChange}
                placeholder={'Vé máy bay khứ hồi\nKhách sạn 4 sao\nCác bữa ăn theo chương trình'}
                className="form-textarea"
                rows={4}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Không bao gồm (mỗi dòng một ý)</label>
              <textarea
                name="excludes"
                value={formData.excludes}
                onChange={handleChange}
                placeholder={'Chi phí cá nhân\nTiền tip hướng dẫn viên'}
                className="form-textarea"
                rows={4}
              />
            </div>
          </div>

          {/* Cần mang theo / Lưu ý */}
          <div className="form-row">
            <div className="form-group">
              <label className="form-label">Cần mang theo (mỗi dòng một ý)</label>
              <textarea
                name="what_to_bring"
                value={formData.what_to_bring}
                onChange={handleChange}
                placeholder={'CCCD / Hộ chiếu còn hạn\nGiày thể thao đi bộ\nThuốc cá nhân'}
                className="form-textarea"
                rows={4}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Lưu ý (mỗi dòng một ý)</label>
              <textarea
                name="notes"
                value={formData.notes}
                onChange={handleChange}
                placeholder={'Có mặt trước giờ khởi hành 30 phút\nGiá trẻ em áp dụng theo quy định'}
                className="form-textarea"
                rows={4}
              />
            </div>
          </div>

          {/* Hình ảnh */}
          <div className="form-group">
            <label className="form-label">
              Hình ảnh ({formData.gallery.length}/{MAX_IMAGES}) — ảnh đầu tiên là ảnh đại diện
            </label>

            {formData.gallery.length > 0 && (
              <div className="image-preview-grid">
                {formData.gallery.map((src, index) => (
                  <div key={index} className={`image-preview ${index === 0 ? 'is-cover' : ''}`}>
                    <img src={src} alt={`Ảnh ${index + 1}`} />
                    {index === 0 ? (
                      <span className="image-cover-badge">Ảnh đại diện</span>
                    ) : (
                      <button
                        type="button"
                        className="image-cover-btn"
                        onClick={() => handleMakeCover(index)}
                      >
                        Đặt làm đại diện
                      </button>
                    )}
                    <button
                      type="button"
                      className="image-remove-btn"
                      onClick={() => handleRemoveImage(index)}
                      title="Xoá ảnh"
                    >
                      <FiX size={14} />
                    </button>
                  </div>
                ))}
              </div>
            )}

            <div
              className="upload-area"
              onDrop={handleDrop}
              onDragOver={(e) => e.preventDefault()}
              onClick={() => fileInputRef.current?.click()}
            >
              <FiUpload size={32} className="upload-icon" />
              <p className="upload-text">
                {processingImages ? 'Đang xử lý ảnh...' : 'Kéo thả hoặc click để thêm ảnh'}
              </p>
              <input
                type="file"
                ref={fileInputRef}
                multiple
                accept="image/*"
                onChange={handleFileChange}
                style={{ display: 'none' }}
              />
            </div>

            <div className="inline-add">
              <input
                type="url"
                value={imageUrl}
                onChange={(e) => setImageUrl(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    handleAddImageUrl();
                  }
                }}
                placeholder="Hoặc dán link ảnh (https://...)"
                className="form-input"
              />
              <button type="button" className="btn-inline-add" onClick={handleAddImageUrl}>
                <FiPlus size={16} /> Thêm link
              </button>
            </div>
          </div>

          {/* Lịch khởi hành + giờ/điểm tập trung + phân công nhân viên */}
          <DepartureListEditor
            departures={formData.departures}
            seats={formData.seats}
            newDate={newDate}
            onNewDateChange={setNewDate}
            onSeatsChange={handleChange}
            onDeparturesChange={(next) =>
              setFormData((prev) => ({ ...prev, departures: next }))
            }
            staffList={staffList}
            soDem={parseSoDem(formData.duration)}
          />

          {/* Row 2 cột: Thời lượng + Hãng */}
          <div className="form-row">
            <div className="form-group">
              <label className="form-label">Thời lượng</label>
              <input
                type="text"
                name="duration"
                value={formData.duration}
                onChange={handleChange}
                placeholder="VD: 5 ngày 4 đêm"
                className="form-input"
                required
              />
            </div>
            <div className="form-group">
              <label className="form-label">Hãng / Phương tiện</label>
              <input
                type="text"
                name="airline"
                list="airline-goi-y"
                value={formData.airline}
                onChange={handleChange}
                placeholder="VD: Vietnam Airlines, Xe limousine..."
                className="form-input"
              />
              <datalist id="airline-goi-y">
                {AIRLINE_OPTIONS.map((opt) => (
                  <option key={opt} value={opt} />
                ))}
              </datalist>
            </div>
          </div>

          {/* Row 2 cột: Nơi khởi hành + Giá */}
          <div className="form-row">
            <div className="form-group">
              <label className="form-label">Nơi khởi hành</label>
              <input
                type="text"
                name="departure"
                value={formData.departure}
                onChange={handleChange}
                placeholder="VD: TP. Hồ Chí Minh"
                className="form-input"
                required
              />
            </div>
            <div className="form-group">
              <label className="form-label">Giá</label>
              <input
                type="number"
                name="price"
                value={formData.price}
                onChange={handleChange}
                placeholder="Nhập giá tour (VND)"
                className="form-input"
                required
              />
            </div>
          </div>

          <div className="form-buttons">
            <button type="button" className="btn-cancel" onClick={() => navigate('/admin/tours')}>
              Hủy
            </button>
            <button type="submit" className="btn-confirm" disabled={saving || processingImages}>
              {saving ? 'Đang lưu...' : isEditMode ? 'Cập nhật' : 'Xác nhận'}
            </button>
          </div>
        </form>
      </main>
    </div>
  );
};

export default AddTourPage;
