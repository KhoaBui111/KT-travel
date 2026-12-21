import React, { useEffect, useState } from 'react';
import { useNavigate, useLocation, Navigate } from 'react-router-dom';
import Header from '../common/Header';
import Stepper from '../common/Stepper';
import { buildBookingPayload, quoteBooking, getAgeGroups } from '../../services/bookingService';
import { getMe } from '../../services/authService';
import { notify } from '../common/feedback';
import './CustomerInfoPage.css';

/**
 * CustomerInfoPage - Trang điền thông tin khách hàng (Bước 2)
 * - Thông tin người liên hệ: họ tên, giới tính, SĐT, email
 * - Danh sách hành khách: họ tên, ngày sinh, giới tính (backend dùng ngày sinh để xếp nhóm tuổi)
 * Bấm "Xác nhận thông tin" -> gọi API báo giá (/api/bookings/quote/) -> sang bước Xác nhận
 */

// Nhóm tuổi mặc định (dùng tạm nếu chưa tải được bảng nhom_tuoi từ backend)

const TEN_TOI_THIEU = 2; // họ tên tối thiểu 2 ký tự (khớp với kiểm tra ở backend)
const NHOM_MAC_DINH = [
  { ten_nhom: 'Người lớn', tuoi_tu: 12, tuoi_den: 120 },
  { ten_nhom: 'Trẻ em', tuoi_tu: 2, tuoi_den: 11 },
  { ten_nhom: 'Em bé', tuoi_tu: 0, tuoi_den: 1 },
];
const THU_TU = ['Người lớn', 'Trẻ em', 'Em bé'];

// Tạo sẵn các dòng hành khách theo số người lớn / trẻ em / em bé đã chọn ở trang chi tiết tour
let maTam = 0;
const taoHanhKhach = (adults, children, infants) => {
  const ds = [];
  const them = (loai, soLuong) => {
    for (let i = 0; i < soLuong; i++) {
      ds.push({ key: ++maTam, loai, fullName: '', birthDate: '', gender: 'Nam' });
    }
  };
  them('Người lớn', adults);
  them('Trẻ em', children);
  them('Em bé', infants);
  return ds;
};

// Tuổi tròn tại ngày khởi hành (cùng công thức với backend: services.tinh_tuoi)
const tinhTuoi = (ngaySinh, taiNgay) => {
  const [y1, m1, d1] = ngaySinh.split('-').map(Number);
  const [y2, m2, d2] = taiNgay.split('-').map(Number);
  return y2 - y1 - (m2 < m1 || (m2 === m1 && d2 < d1) ? 1 : 0);
};
const dinhDang = (iso) => iso.split('-').reverse().join('/');

const CustomerInfoPage = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const bookingState = location.state || {};

  // State quản lý form người liên hệ
  const [formData, setFormData] = useState({
    fullName: localStorage.getItem('userName') || '',
    gender: 'Nam',
    phone: '',
    email: localStorage.getItem('userEmail') || '',
    nationality: 'Việt Nam'
  });
  const [passengers, setPassengers] = useState(() =>
    taoHanhKhach(bookingState.adults || 1, bookingState.children || 0, bookingState.infants || 0)
  );
  const [loading, setLoading] = useState(false);
  const [cacNhom, setCacNhom] = useState(NHOM_MAC_DINH);

  useEffect(() => {
    getAgeGroups().then(setCacNhom).catch(() => {}); // lỗi mạng -> giữ quy tắc mặc định
    // Điền sẵn SĐT (và họ tên) đã khai lúc đăng ký; ô nào khách đã gõ thì giữ nguyên
    getMe()
      .then((tk) => setFormData((prev) => ({
        ...prev,
        fullName: prev.fullName || tk.ho_ten || '',
        phone: prev.phone || tk.so_dien_thoai || '',
      })))
      .catch(() => {}); // chưa đăng nhập / lỗi mạng -> khách tự nhập
  }, []);

  // Vào thẳng URL mà không qua trang chi tiết tour -> quay về trang chủ
  if (!bookingState.departure) return <Navigate to="/" replace />;

  const ngayDi = bookingState.departure.date; // 'YYYY-MM-DD'

  // Kiểm tra ngày sinh có khớp nhóm đã chọn không. Trả null nếu khớp / chưa nhập.
  const kiemTra = (p) => {
    if (!p.birthDate) return null;
    const tuoi = tinhTuoi(p.birthDate, ngayDi);
    const dung = cacNhom.find((n) => n.tuoi_tu <= tuoi && tuoi <= n.tuoi_den);
    if (!dung) return { tuoi, dung: null };
    if (dung.ten_nhom === p.loai) return null;
    return { tuoi, dung };
  };
  const nhomCuaLoai = (loai) => cacNhom.find((n) => n.ten_nhom === loai) || {};
  const soLuong = (loai) => passengers.filter((p) => p.loai === loai).length;

  // Đổi nhóm theo lựa chọn của khách (không tự đổi)
  const chuyenNhom = (index, loaiMoi) => {
    setPassengers((prev) => {
      const moi = prev.map((p, i) => (i === index ? { ...p, loai: loaiMoi } : p));
      return [...moi].sort((a, b) => THU_TU.indexOf(a.loai) - THU_TU.indexOf(b.loai));
    });
  };

  // Xử lý thay đổi input người liên hệ
  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({ ...prev, [name]: value }));
  };

  // Xử lý thay đổi thông tin 1 hành khách
  const handlePassengerChange = (index, field, value) => {
    setPassengers(prev => prev.map((p, i) => (i === index ? { ...p, [field]: value } : p)));
  };

  // Hành khách 1 thường chính là người liên hệ -> chép nhanh họ tên + giới tính
  const copyContactToFirst = () => {
    handlePassengerChange(0, 'fullName', formData.fullName);
    handlePassengerChange(0, 'gender', formData.gender);
  };

  // Xử lý submit form: hỏi backend báo giá trước khi sang bước xác nhận
  const handleSubmit = async (e) => {
    e.preventDefault();
    // Họ tên người liên hệ và từng hành khách phải có ít nhất 2 ký tự (bỏ khoảng trắng thừa)
    const tenNgan = (ten) => (ten || '').trim().replace(/\s+/g, ' ').length < TEN_TOI_THIEU;
    const loiTen = [];
    if (tenNgan(formData.fullName)) loiTen.push('• Họ tên người liên hệ');
    passengers.forEach((p, i) => {
      if (tenNgan(p.fullName)) loiTen.push(`• Họ tên hành khách ${i + 1} (${p.loai})`);
    });
    if (loiTen.length) {
      notify.error(`Họ tên phải có ít nhất ${TEN_TOI_THIEU} ký tự:\n` + loiTen.join('\n'));
      return;
    }
    // Còn hành khách nhập ngày sinh lệch nhóm -> không gửi, báo rõ từng người
    const loi = passengers
      .map((p, i) => ({ p, i, kq: kiemTra(p) }))
      .filter((x) => x.kq)
      .map(({ p, i }) => `• Hành khách ${i + 1} (${p.fullName || p.loai})`);
    if (loi.length) {
      notify.error(
        'Ngày sinh chưa khớp với nhóm khách đã chọn:\n' + loi.join('\n') +
          '\n\nVui lòng sửa ngày sinh hoặc bấm nút chuyển nhóm ở ô cảnh báo màu vàng.'
      );
      return;
    }
    if (soLuong('Người lớn') < 1) {
      notify.error('Mỗi đơn cần ít nhất 1 người lớn.');
      return;
    }
    if (soLuong('Em bé') > soLuong('Người lớn')) {
      notify.error('Mỗi em bé phải đi kèm 1 người lớn.');
      return;
    }
    setLoading(true);
    try {
      const quote = await quoteBooking(
        buildBookingPayload({ departureId: bookingState.departure.id, passengers })
      );
      if (!quote.du_cho) {
        notify.error(`Ngày này chỉ còn ${quote.con_cho} chỗ, không đủ cho ${quote.so_cho_can} khách.`);
        return;
      }
      navigate('/booking/confirm', {
        state: { ...bookingState, customerInfo: formData, passengers, quote }
      });
    } catch (err) {
      notify.error(err.message); // vd: "Mỗi đơn cần ít nhất 1 người lớn (từ 12 tuổi)."
    } finally {
      setLoading(false);
    }
  };

  // Xử lý hủy - quay lại trang trước
  const handleCancel = () => {
    navigate(-1);
  };

  const today = new Date().toISOString().slice(0, 10);

  return (
    <div className="customer-info-page">
      <Header isLoggedIn={true} />
      <Stepper currentStep={2} />

      <div className="customer-info-container">
        {/* Heading */}
        <div className="customer-info-heading">
          <h2>Thông tin khách hàng</h2>
        </div>

        {/* Form điền thông tin */}
        <form className="customer-info-form" onSubmit={handleSubmit}>
          <h3 className="section-title">Người liên hệ</h3>

          {/* Họ tên */}
          <div className="form-group">
            <label htmlFor="fullName">Họ tên</label>
            <input
              type="text"
              id="fullName"
              name="fullName"
              value={formData.fullName}
              onChange={handleChange}
              placeholder="Nhập họ và tên"
              minLength={TEN_TOI_THIEU}
              required
            />
          </div>

          {/* Giới tính */}
          <div className="form-group">
            <label>Giới tính</label>
            <div className="radio-group">
              {['Nam', 'Nữ'].map((g) => (
                <label className="radio-label" key={g}>
                  <input
                    type="radio"
                    name="gender"
                    value={g}
                    checked={formData.gender === g}
                    onChange={handleChange}
                  />
                  <span className="radio-custom"></span>
                  {g}
                </label>
              ))}
            </div>
          </div>

          {/* Số điện thoại */}
          <div className="form-group">
            <label htmlFor="phone">Số điện thoại</label>
            <input
              type="text"
              id="phone"
              name="phone"
              value={formData.phone}
              onChange={handleChange}
              placeholder="VD: 0909123456"
              pattern="0[0-9 .\-]{9,13}"
              title="Số điện thoại 10–11 chữ số, bắt đầu bằng 0"
              required
            />
          </div>

          {/* Email */}
          <div className="form-group">
            <label htmlFor="email">Email</label>
            <input
              type="email"
              id="email"
              name="email"
              value={formData.email}
              onChange={handleChange}
              placeholder="Nhập email"
              required
            />
          </div>

          {/* Quốc tịch */}
          <div className="form-group">
            <label htmlFor="nationality">Quốc tịch</label>
            <input
              type="text"
              id="nationality"
              name="nationality"
              value={formData.nationality}
              onChange={handleChange}
              placeholder="Nhập quốc tịch"
            />
          </div>

          {/* Danh sách hành khách */}
          <h3 className="section-title">
            Danh sách hành khách ({passengers.length})
            <button type="button" className="link-btn" onClick={copyContactToFirst}>
              Hành khách 1 là người liên hệ
            </button>
          </h3>
          <p className="section-hint">
            Ngày sinh dùng để tính giá theo độ tuổi tại ngày khởi hành
            ({bookingState.selectedDate}).
          </p>

          <p className="section-hint">
            Hiện có: {soLuong('Người lớn')} người lớn · {soLuong('Trẻ em')} trẻ em · {soLuong('Em bé')} em bé
          </p>

          {passengers.map((p, index) => {
            const nhom = nhomCuaLoai(p.loai);
            const thuTu = passengers.slice(0, index + 1).filter((x) => x.loai === p.loai).length;
            const kq = kiemTra(p);
            return (
              <div
                className="passenger-card"
                key={p.key}
                style={kq ? { borderColor: '#F5A623', boxShadow: '0 0 0 2px rgba(245,166,35,0.25)' } : undefined}
              >
                <div className="passenger-title">
                  {p.loai} {thuTu} <span>({nhom.tuoi_tu}–{nhom.tuoi_den} tuổi tại ngày khởi hành)</span>
                </div>
                <div className="passenger-row">
                  <div className="form-group">
                    <label>Họ tên</label>
                    <input
                      type="text"
                      value={p.fullName}
                      onChange={(e) => handlePassengerChange(index, 'fullName', e.target.value)}
                      placeholder="Họ tên như trên giấy tờ"
                      minLength={TEN_TOI_THIEU}
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label>Ngày sinh</label>
                    <input
                      type="date"
                      value={p.birthDate}
                      max={today}
                      onChange={(e) => handlePassengerChange(index, 'birthDate', e.target.value)}
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label>Giới tính</label>
                    <select
                      value={p.gender}
                      onChange={(e) => handlePassengerChange(index, 'gender', e.target.value)}
                    >
                      <option value="Nam">Nam</option>
                      <option value="Nữ">Nữ</option>
                    </select>
                  </div>
                </div>

                {/* Cảnh báo ngày sinh lệch nhóm: KHÔNG tự đổi, để khách chọn */}
                {kq && (
                  <div
                    role="alert"
                    style={{ marginTop: 10, padding: '10px 12px', borderRadius: 8, background: '#FFF7E6', border: '1px solid #F5A623', fontSize: '0.92rem' }}
                  >
                    ⚠️ <strong>Ngày sinh có thể bị nhập sai.</strong> Sinh ngày {dinhDang(p.birthDate)} thì tới ngày
                    khởi hành ({dinhDang(ngayDi)}) hành khách này <strong>{kq.tuoi} tuổi</strong>
                    {kq.dung
                      ? <>, thuộc nhóm <strong>{kq.dung.ten_nhom}</strong>, không phải <strong>{p.loai}</strong> như bạn đã chọn.</>
                      : <>, không thuộc nhóm tuổi nào.</>}
                    <div style={{ marginTop: 8, display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                      <span>Hãy sửa lại ngày sinh</span>
                      {kq.dung && (
                        <>
                          <span>hoặc</span>
                          <button
                            type="button"
                            className="link-btn"
                            onClick={() => chuyenNhom(index, kq.dung.ten_nhom)}
                            style={{ fontWeight: 700 }}
                          >
                            Chuyển hành khách này sang {kq.dung.ten_nhom}
                          </button>
                          <small style={{ color: '#888' }}>(giá sẽ tính lại theo nhóm mới)</small>
                        </>
                      )}
                    </div>
                  </div>
                )}
              </div>
            );
          })}

          {/* Buttons */}
          <div className="form-buttons">
            <button type="button" className="btn-cancel" onClick={handleCancel}>
              Hủy
            </button>
            <button type="submit" className="btn-confirm" disabled={loading}>
              {loading ? 'Đang kiểm tra...' : 'Xác nhận thông tin'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default CustomerInfoPage;
