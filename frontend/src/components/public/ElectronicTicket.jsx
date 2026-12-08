import React from 'react';
import {
  FiCalendar,
  FiClock,
  FiMapPin,
  FiPhone,
  FiPrinter,
  FiUser,
  FiCheck,
  FiUsers,
  FiCreditCard,
  FiRefreshCw,
} from 'react-icons/fi';
import { formatCurrency } from '../../data/mockData';
import { TRANG_THAI_DON, PHUONG_THUC_TT } from '../../services/bookingService';
import {
  chuanHoaLichTrinh,
  congNgayISO,
  formatGio,
  formatNgay,
  formatNgayGio,
  PHUONG_THUC_HOAN,
  tachDong,
  TRANG_THAI_HOAN,
  VAI_TRO_NHAN_VIEN,
} from '../../utils/tripFormatters';
import { DEFAULT_HOTLINE } from '../../services/sharedInfo';
import './ElectronicTicket.css';

const GIOI_TINH = { NAM: 'Nam', NU: 'Nữ', KHAC: 'Khác' };

const nhomLuuTru = (ds) => {
  const groups = [];
  for (const item of ds) {
    const dem = Number(item.dem_thu);
    const name = (item.ten_khach_san || '').trim();
    const addr = (item.dia_chi || '').trim();
    const phone = (item.so_dien_thoai || '').trim();
    const note = (item.ghi_chu || '').trim();
    const prev = groups[groups.length - 1];

    if (
      prev &&
      dem === prev.endNight + 1 &&
      name.toLowerCase() === prev.ten_khach_san.toLowerCase() &&
      addr.toLowerCase() === prev.dia_chi.toLowerCase()
    ) {
      prev.endNight = dem;
      prev.endDate = item.ngay || prev.endDate;
      if (!prev.so_dien_thoai && phone) prev.so_dien_thoai = phone;
      if (note && !prev.notes.includes(note)) prev.notes.push(note);
    } else {
      groups.push({
        startNight: dem,
        endNight: dem,
        startDate: item.ngay || '',
        endDate: item.ngay || '',
        ten_khach_san: name,
        dia_chi: addr,
        so_dien_thoai: phone,
        notes: note ? [note] : [],
      });
    }
  }
  return groups;
};

/**
 * ElectronicTicket - Vé điện tử cho 1 đơn đặt tour.
 * Vé điện tử hiển thị trong lịch sử đơn của khách đã đăng nhập.
 */
const ElectronicTicket = ({ booking }) => {
  if (!booking) return null;

  const maDon = booking.id ?? booking.ma_don;
  const tt = TRANG_THAI_DON[booking.trang_thai] || { label: booking.trang_thai, className: '' };
  const gioTapTrung = formatGio(booking.gio_tap_trung);
  const diemTapTrung = booking.diem_tap_trung?.trim();
  const hotline = booking.hotline?.trim() || DEFAULT_HOTLINE;
  const nhanVien = Array.isArray(booking.nhan_vien) ? booking.nhan_vien : [];
  const hanhKhach = Array.isArray(booking.hanh_khach) ? booking.hanh_khach : [];
  const lichTrinh = chuanHoaLichTrinh(booking.lich_trinh);
  const canMangTheo = tachDong(booking.can_mang_theo);
  const luuTru = Array.isArray(booking.luu_tru)
    ? [...booking.luu_tru].sort((a, b) => (a.dem_thu ?? 0) - (b.dem_thu ?? 0))
    : [];
  const luuTruGroups = nhomLuuTru(luuTru);
  const hoanTien = booking.hoan_tien;
  const daHuy = booking.trang_thai === 'DA_HUY';

  const ttHoan = hoanTien
    ? TRANG_THAI_HOAN[hoanTien.trang_thai] || {
        label: hoanTien.trang_thai_hien_thi || hoanTien.trang_thai,
        className: hoanTien.trang_thai === 'DA_HOAN' ? 'refund-done' : 'refund-pending',
      }
    : null;

  return (
    <article className="eticket">
      {/* Đầu vé: thương hiệu, mã đơn, trạng thái, nút In vé */}
      <header className="eticket-header">
        <div className="eticket-header-top">
          <div className="eticket-brand-row">
            <span className="eticket-badge-brand">VÉ ĐIỆN TỬ · KT TRAVEL</span>
            <span className="eticket-code">Mã đơn #{maDon}</span>
          </div>
          <div className="eticket-header-actions">
            <span className={`eticket-status ${tt.className}`}>{tt.label}</span>
            <button
              type="button"
              className="eticket-print-btn no-print"
              onClick={() => window.print()}
            >
              <FiPrinter size={16} />
              <span>In vé</span>
            </button>
          </div>
        </div>

        <h1 className="eticket-tour-name">{booking.ten_tour}</h1>
        {booking.duration && <p className="eticket-duration">{booking.duration}</p>}
      </header>

      {/* Khối nổi bật: Ngày, Giờ & Điểm tập trung */}
      <section className="eticket-highlight-grid">
        <div className="eticket-highlight-item">
          <div className="eticket-hl-label">
            <FiCalendar size={15} /> Thời gian chuyến đi
          </div>
          <div className="eticket-hl-value">
            {formatNgay(booking.ngay_khoi_hanh)} → {formatNgay(booking.ngay_ket_thuc)}
          </div>
        </div>

        <div className="eticket-highlight-item">
          <div className="eticket-hl-label">
            <FiClock size={15} /> Giờ tập trung
          </div>
          <div className="eticket-hl-value">
            {gioTapTrung || <span className="eticket-muted">Đang cập nhật</span>}
          </div>
        </div>

        <div className="eticket-highlight-item eticket-hl-wide">
          <div className="eticket-hl-label">
            <FiMapPin size={15} /> Điểm tập trung
          </div>
          <div className="eticket-hl-value">
            {diemTapTrung || <span className="eticket-muted">Đang cập nhật</span>}
          </div>
        </div>
      </section>

      {/* Khối nhân viên phụ trách + Hotline */}
      {(!daHuy || nhanVien.length > 0 || hotline) && (
        <section className="eticket-section">
          <h2 className="eticket-section-title">
            <FiUser size={17} /> Hướng dẫn viên &amp; Hỗ trợ chuyến đi
          </h2>

          {!daHuy && (
            nhanVien.length > 0 ? (
              <div className="eticket-staff-grid">
                {nhanVien.map((nv, idx) => {
                  const vaiTro =
                    nv.vai_tro_hien_thi || VAI_TRO_NHAN_VIEN[nv.vai_tro] || nv.vai_tro || 'Nhân viên';
                  const sdtHref = nv.so_dien_thoai
                    ? `tel:${String(nv.so_dien_thoai).replace(/\s+/g, '')}`
                    : null;
                  return (
                    <div key={`${nv.vai_tro || 'nv'}-${idx}`} className="eticket-staff-card">
                      <span className="eticket-staff-role">{vaiTro}</span>
                      <strong className="eticket-staff-name">{nv.ten}</strong>
                      {nv.so_dien_thoai && (
                        <a href={sdtHref} className="eticket-tel-link">
                          <FiPhone size={14} /> {nv.so_dien_thoai}
                        </a>
                      )}
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="eticket-staff-notice">
                {booking.ngay_hien_nhan_vien
                  ? `Thông tin hướng dẫn viên sẽ có từ ngày ${formatNgay(booking.ngay_hien_nhan_vien)}`
                  : 'Thông tin hướng dẫn viên sẽ được cập nhật trước ngày khởi hành.'}
              </div>
            )
          )}

          {daHuy && nhanVien.length > 0 && (
            <div className="eticket-staff-grid">
              {nhanVien.map((nv, idx) => (
                <div key={`${nv.vai_tro || 'nv'}-${idx}`} className="eticket-staff-card">
                  <span className="eticket-staff-role">
                    {nv.vai_tro_hien_thi || VAI_TRO_NHAN_VIEN[nv.vai_tro] || nv.vai_tro}
                  </span>
                  <strong className="eticket-staff-name">{nv.ten}</strong>
                </div>
              ))}
            </div>
          )}

          {hotline && (
            <div className="eticket-hotline-bar">
              <span>Hotline hỗ trợ công ty:</span>
              <a
                href={`tel:${hotline.replace(/\s+/g, '')}`}
                className="eticket-tel-link eticket-hotline-link"
              >
                <FiPhone size={14} /> {hotline}
              </a>
            </div>
          )}
        </section>
      )}

      {/* Khách sạn & nhận phòng */}
      <section className="eticket-section">
        <h2 className="eticket-section-title">🏨 Khách sạn &amp; nhận phòng</h2>
        {luuTru.length === 0 ? (
          <p className="eticket-hotel-empty">
            Khách sạn sẽ được cập nhật khi đợt khởi hành được xác nhận.
          </p>
        ) : (
          <>
            <div className="eticket-hotel-list">
              {luuTruGroups.map((group, idx) => {
                const mapQuery = encodeURIComponent(
                  `${group.ten_khach_san}, ${group.dia_chi}`
                );
                const mapUrl = `https://www.google.com/maps/search/?api=1&query=${mapQuery}`;
                const telHref = group.so_dien_thoai
                  ? `tel:${group.so_dien_thoai.replace(/\s+/g, '')}`
                  : null;
                const isRange = group.endNight > group.startNight;
                const checkoutDate = isRange ? congNgayISO(group.endDate, 1) : '';
                const dateLabel = isRange
                  ? group.startDate && checkoutDate
                    ? ` (${formatNgay(group.startDate)} – ${formatNgay(checkoutDate)})`
                    : ''
                  : group.startDate
                    ? ` (${formatNgay(group.startDate)})`
                    : '';
                const nightLabel = isRange
                  ? `Đêm ${group.startNight}–${group.endNight}`
                  : `Đêm ${group.startNight}`;
                const noteText = group.notes.join('; ');

                return (
                  <div key={`${group.startNight}-${group.endNight}-${idx}`} className="eticket-hotel-item">
                    <div className="eticket-hotel-main">
                      <span>
                        <strong>
                          {nightLabel}
                          {dateLabel}:
                        </strong>{' '}
                        {group.ten_khach_san} — {group.dia_chi}
                      </span>
                      <a
                        href={mapUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="eticket-map-link"
                      >
                        <FiMapPin size={13} /> Xem bản đồ
                      </a>
                    </div>
                    {(group.so_dien_thoai || noteText) && (
                      <div className="eticket-hotel-meta">
                        {group.so_dien_thoai && (
                          <a href={telHref} className="eticket-tel-link">
                            <FiPhone size={13} /> {group.so_dien_thoai}
                          </a>
                        )}
                        {noteText && (
                          <span className="eticket-hotel-note">Ghi chú: {noteText}</span>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
            <p className="eticket-hotel-footer">
              Nhận phòng sau 14:00, trả phòng trước 12:00. HDV làm thủ tục nhận phòng cho cả đoàn.
            </p>
          </>
        )}
      </section>

      {/* Khối hoàn tiền (đơn đã huỷ) */}
      {daHuy && (
        <section className="eticket-section eticket-refund-section">
          <div className="eticket-refund-header">
            <h2 className="eticket-section-title" style={{ marginBottom: 0 }}>
              <FiRefreshCw size={17} /> Thông tin huỷ đơn &amp; hoàn tiền
            </h2>
            {ttHoan && <span className={`eticket-refund-badge ${ttHoan.className}`}>{ttHoan.label}</span>}
          </div>

          <div className="eticket-kv-grid">
            <div className="eticket-kv">
              <span className="eticket-k">Ngày huỷ</span>
              <span className="eticket-v">{formatNgayGio(booking.ngay_huy)}</span>
            </div>
            <div className="eticket-kv">
              <span className="eticket-k">Lý do huỷ</span>
              <span className="eticket-v">{booking.ly_do_huy || '—'}</span>
            </div>
            <div className="eticket-kv">
              <span className="eticket-k">Phí huỷ</span>
              <span className="eticket-v">{formatCurrency(booking.phi_huy || 0)}</span>
            </div>
            <div className="eticket-kv">
              <span className="eticket-k">Số tiền hoàn</span>
              <span className="eticket-v eticket-money">
                {formatCurrency(hoanTien?.so_tien ?? booking.so_tien_hoan ?? 0)}
              </span>
            </div>

            {hoanTien && (
              <>
                <div className="eticket-kv">
                  <span className="eticket-k">Cách hoàn</span>
                  <span className="eticket-v">
                    {hoanTien.phuong_thuc
                      ? PHUONG_THUC_HOAN[hoanTien.phuong_thuc] || hoanTien.phuong_thuc
                      : 'Đang chờ xử lý'}
                  </span>
                </div>
                <div className="eticket-kv">
                  <span className="eticket-k">Mã giao dịch hoàn</span>
                  <span className="eticket-v">{hoanTien.ma_giao_dich || '—'}</span>
                </div>
                <div className="eticket-kv">
                  <span className="eticket-k">Ngày hoàn</span>
                  <span className="eticket-v">
                    {hoanTien.ngay_hoan ? formatNgayGio(hoanTien.ngay_hoan) : '—'}
                  </span>
                </div>
              </>
            )}
          </div>
        </section>
      )}

      {/* Thông tin liên hệ & thanh toán */}
      <section className="eticket-section">
        <h2 className="eticket-section-title">
          <FiCreditCard size={17} /> Thông tin đặt chỗ &amp; thanh toán
        </h2>
        <div className="eticket-kv-grid">
          <div className="eticket-kv">
            <span className="eticket-k">Người liên hệ</span>
            <span className="eticket-v">{booking.ho_ten_lien_he || '—'}</span>
          </div>
          <div className="eticket-kv">
            <span className="eticket-k">Số điện thoại</span>
            <span className="eticket-v">{booking.sdt_lien_he || '—'}</span>
          </div>
          {booking.email_lien_he && (
            <div className="eticket-kv">
              <span className="eticket-k">Email</span>
              <span className="eticket-v">{booking.email_lien_he}</span>
            </div>
          )}
          <div className="eticket-kv">
            <span className="eticket-k">Số lượng khách</span>
            <span className="eticket-v">
              {booking.so_nguoi_lon ?? 0} người lớn, {booking.so_tre_em ?? 0} trẻ em,{' '}
              {booking.so_em_be ?? 0} em bé
            </span>
          </div>
          <div className="eticket-kv">
            <span className="eticket-k">Phương thức thanh toán</span>
            <span className="eticket-v">
              {PHUONG_THUC_TT[booking.phuong_thuc_tt] || booking.phuong_thuc_tt || '—'}
            </span>
          </div>
          <div className="eticket-kv">
            <span className="eticket-k">Tổng tiền</span>
            <span className="eticket-v eticket-money">
              {formatCurrency(booking.tong_tien || 0)}
            </span>
          </div>
          <div className="eticket-kv">
            <span className="eticket-k">Ngày đặt</span>
            <span className="eticket-v">{formatNgayGio(booking.ngay_dat)}</span>
          </div>
          {booking.trang_thai === 'CHO_THANH_TOAN' && booking.han_giu_cho && (
            <div className="eticket-kv">
              <span className="eticket-k">Giữ chỗ đến</span>
              <span className="eticket-v eticket-warn">{formatNgayGio(booking.han_giu_cho)}</span>
            </div>
          )}
        </div>
      </section>

      {/* Danh sách hành khách */}
      {hanhKhach.length > 0 && (
        <section className="eticket-section">
          <h2 className="eticket-section-title">
            <FiUsers size={17} /> Danh sách hành khách ({hanhKhach.length})
          </h2>
          <div className="eticket-passenger-list">
            {hanhKhach.map((hk, idx) => (
              <div key={hk.ma_hk ?? idx} className="eticket-passenger-row">
                <div className="eticket-passenger-info">
                  <span className="eticket-passenger-index">{idx + 1}</span>
                  <div>
                    <div className="eticket-passenger-name">{hk.ho_ten}</div>
                    <div className="eticket-passenger-meta">
                      {[hk.nhom, formatNgay(hk.ngay_sinh), hk.gioi_tinh ? GIOI_TINH[hk.gioi_tinh] : null]
                        .filter(Boolean)
                        .join(' · ')}
                    </div>
                  </div>
                </div>
                <div className="eticket-passenger-price">
                  {Number(hk.don_gia) > 0 ? formatCurrency(hk.don_gia) : 'Miễn phí'}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Lịch trình rút gọn */}
      {lichTrinh.length > 0 && (
        <section className="eticket-section">
          <h2 className="eticket-section-title">Lịch trình rút gọn</h2>
          <ol className="eticket-itinerary-list">
            {lichTrinh.map((item) => (
              <li key={item.day} className="eticket-itinerary-item">
                <span className="eticket-itinerary-day">Ngày {item.day}</span>
                <div className="eticket-itinerary-detail">
                  <div className="eticket-itinerary-title">
                    {item.title || `Chương trình ngày ${item.day}`}
                    {item.meals && (
                      <span className="eticket-itinerary-meals">Bữa ăn: {item.meals}</span>
                    )}
                  </div>
                  {item.content && <p className="eticket-itinerary-content">{item.content}</p>}
                </div>
              </li>
            ))}
          </ol>
        </section>
      )}

      {/* Cần mang theo */}
      {canMangTheo.length > 0 && (
        <section className="eticket-section">
          <h2 className="eticket-section-title">Cần mang theo</h2>
          <ul className="eticket-bring-list">
            {canMangTheo.map((item, idx) => (
              <li key={idx} className="eticket-bring-item">
                <FiCheck className="eticket-bring-icon" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </article>
  );
};

export default ElectronicTicket;
