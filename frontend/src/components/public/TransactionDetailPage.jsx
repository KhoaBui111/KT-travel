import React, { useEffect, useState } from 'react';
import { useParams, Link, Navigate } from 'react-router-dom';
import { FiChevronRight } from 'react-icons/fi';
import Header from '../common/Header';
import { formatCurrency } from '../../data/mockData';
import {
  getBooking,
  previewCancel,
  cancelBooking,
  startVnpayPayment,
  reviewBooking,
  TRANG_THAI_DON,
  PHUONG_THUC_TT
} from '../../services/bookingService';
import StarRating from '../common/StarRating';
import { notify, confirmDialog, promptDialog } from '../common/feedback';
import './TransactionDetailPage.css';

/**
 * TransactionDetailPage - Chi tiết 1 đơn đặt tour + huỷ đơn
 * - GET  /api/bookings/<id>/          : thông tin đơn + hành khách
 * - GET  /api/bookings/<id>/cancel/   : xem trước phí huỷ (theo bảng chinh_sach_huy)
 * - POST /api/bookings/<id>/cancel/   : huỷ đơn, trả lại chỗ
 * - POST /api/bookings/<id>/vnpay/    : lấy link thanh toán VNPay (đơn VNPay đang chờ thanh toán)
 */
const ngay = (iso) => (iso ? new Date(iso).toLocaleDateString('vi-VN') : '—');
const ngayGio = (iso) =>
  iso ? new Date(iso).toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit', year: 'numeric' }) : '—';
const GIOI_TINH = { NAM: 'Nam', NU: 'Nữ', KHAC: 'Khác' };

const TransactionDetailPage = () => {
  const { id } = useParams();
  const [booking, setBooking] = useState(null);
  const [error, setError] = useState('');
  const [cancelling, setCancelling] = useState(false);
  const [soSao, setSoSao] = useState(0);
  const [noiDung, setNoiDung] = useState('');
  const daDangNhap = !!localStorage.getItem('authToken');

  useEffect(() => {
    if (!daDangNhap) return;
    getBooking(id).then(setBooking).catch((err) => setError(err.message));
  }, [id, daDangNhap]);

  if (!daDangNhap) return <Navigate to="/login" replace />;

  // Huỷ đơn: hỏi backend phí huỷ trước, khách đồng ý mới huỷ thật
  const handleCancel = async () => {
    setCancelling(true);
    try {
      const phi = await previewCancel(booking.id);
      const thongBao = phi.da_thanh_toan
        ? `Còn ${phi.so_ngay_truoc_khoi_hanh} ngày trước khởi hành.\n` +
          `Phí huỷ ${phi.ty_le_phi}%: ${formatCurrency(phi.phi_huy)}\n` +
          `Số tiền được hoàn: ${formatCurrency(phi.so_tien_hoan)}`
        : 'Đơn chưa thanh toán nên được huỷ MIỄN PHÍ.';
      const ok = await confirmDialog({
        title: `Bạn chắc chắn muốn huỷ đơn #${booking.id}?`,
        message: thongBao,
        confirmText: 'Huỷ đơn',
        danger: true,
      });
      if (!ok) return;
      const lyDo =
        (await promptDialog({
          title: 'Lý do huỷ (không bắt buộc)',
          placeholder: 'Nhập lý do huỷ',
          defaultValue: '',
        })) ?? '';
      setBooking(await cancelBooking(booking.id, lyDo));
      notify.success('Đã huỷ đơn. Chỗ đã được trả lại cho tour.');
    } catch (err) {
      notify.error(err.message); // vd: "Tour đã khởi hành, không thể huỷ đơn."
    } finally {
      setCancelling(false);
    }
  };

  const handlePay = async () => {
    setCancelling(true);
    try {
      await startVnpayPayment(booking.id); // chuyển sang trang VNPay
    } catch (err) {
      notify.error(err.message);
      setCancelling(false);
    }
  };

  // Đánh giá: chỉ đơn HOÀN THÀNH, mỗi đơn 1 lần (backend kiểm tra lại)
  const handleReview = async (e) => {
    e.preventDefault();
    if (!soSao) {
      notify.info('Vui lòng chọn số sao.');
      return;
    }
    setCancelling(true);
    try {
      const danhGia = await reviewBooking(booking.id, soSao, noiDung);
      setBooking({ ...booking, danh_gia: danhGia });
      notify.success('Cảm ơn bạn đã đánh giá!');
    } catch (err) {
      notify.error(err.message);
    } finally {
      setCancelling(false);
    }
  };

  // Không tìm thấy / không phải đơn của mình
  if (error) {
    return (
      <div className="transaction-detail-page">
        <Header isLoggedIn={true} />
        <div className="container txn-not-found">
          <h2>Không tìm thấy đơn đặt tour</h2>
          <Link to="/history">Quay lại lịch sử đặt tour</Link>
        </div>
      </div>
    );
  }

  if (!booking) {
    return (
      <div className="transaction-detail-page">
        <Header isLoggedIn={true} />
        <div className="container txn-not-found"><h2>Đang tải...</h2></div>
      </div>
    );
  }

  const tt = TRANG_THAI_DON[booking.trang_thai] || { label: booking.trang_thai };
  const huyDuoc = ['CHO_THANH_TOAN', 'DA_XAC_NHAN'].includes(booking.trang_thai);

  // Danh sách các field hiển thị
  const fields = [
    { label: 'Mã đơn', value: `#${booking.id}` },
    { label: 'Tình trạng', value: tt.label, className: tt.className },
    { label: 'Tên tour', value: booking.ten_tour },
    { label: 'Thời lượng', value: booking.duration },
    { label: 'Khởi hành', value: `${ngay(booking.ngay_khoi_hanh)} → ${ngay(booking.ngay_ket_thuc)}` },
    { label: 'Người liên hệ', value: booking.ho_ten_lien_he },
    { label: 'Số điện thoại', value: booking.sdt_lien_he },
    { label: 'Email', value: booking.email_lien_he },
    {
      label: 'Số khách',
      value: `${booking.so_nguoi_lon} người lớn, ${booking.so_tre_em} trẻ em, ${booking.so_em_be} em bé`
    },
    { label: 'Thanh toán', value: PHUONG_THUC_TT[booking.phuong_thuc_tt] },
    { label: 'Tổng tiền', value: formatCurrency(booking.tong_tien) },
    { label: 'Ngày đặt', value: ngayGio(booking.ngay_dat) },
    ...(booking.trang_thai === 'CHO_THANH_TOAN'
      ? [{ label: 'Giữ chỗ đến', value: ngayGio(booking.han_giu_cho) }]
      : []),
    ...(booking.trang_thai === 'DA_HUY'
      ? [
          { label: 'Ngày huỷ', value: ngayGio(booking.ngay_huy) },
          { label: 'Lý do huỷ', value: booking.ly_do_huy || '—' },
          { label: 'Phí huỷ', value: formatCurrency(booking.phi_huy || 0) },
          { label: 'Tiền hoàn', value: formatCurrency(booking.so_tien_hoan || 0) }
        ]
      : [])
  ];

  return (
    <div className="transaction-detail-page">
      {/* Header - đã đăng nhập */}
      <Header isLoggedIn={true} />

      <div className="container">
        {/* Breadcrumb */}
        <nav className="breadcrumb">
          <Link to="/history" className="breadcrumb-link">Lịch sử đặt tour</Link>
          <FiChevronRight className="breadcrumb-sep" />
          <span className="breadcrumb-current">Đơn #{booking.id}</span>
        </nav>

        <h1 className="txn-detail-heading">Thông tin đơn đặt tour</h1>

        {/* Box thông tin */}
        <div className="txn-info-box">
          {fields.map((field) => (
            <div className="txn-field" key={field.label}>
              <span className="txn-field-label">{field.label}</span>
              <span className={`txn-field-value ${field.className || ''}`}>{field.value}</span>
            </div>
          ))}
        </div>

        {/* Danh sách hành khách */}
        <h2 className="txn-detail-heading">Hành khách</h2>
        <div className="txn-info-box">
          {booking.hanh_khach.map((hk) => (
            <div className="txn-field" key={hk.ma_hk}>
              <span className="txn-field-label">
                {hk.ho_ten} · {hk.nhom} · {ngay(hk.ngay_sinh)}
                {hk.gioi_tinh ? ` · ${GIOI_TINH[hk.gioi_tinh]}` : ''}
              </span>
              <span className="txn-field-value">
                {hk.don_gia > 0 ? formatCurrency(hk.don_gia) : 'Miễn phí'}
              </span>
            </div>
          ))}
        </div>

        {/* Đánh giá tour (đơn đã hoàn thành) */}
        {booking.trang_thai === 'HOAN_THANH' && (
          <>
            <h2 className="txn-detail-heading">Đánh giá chuyến đi</h2>
            <div className="txn-info-box">
              {booking.danh_gia ? (
                <div>
                  <StarRating value={booking.danh_gia.so_sao} />
                  <span style={{ marginLeft: 8, color: '#888' }}>{ngayGio(booking.danh_gia.ngay_danh_gia)}</span>
                  {booking.danh_gia.noi_dung && <p style={{ marginBottom: 0 }}>{booking.danh_gia.noi_dung}</p>}
                </div>
              ) : (
                <form onSubmit={handleReview} style={{ display: 'grid', gap: 12 }}>
                  <div>
                    <StarRating value={soSao} onChange={setSoSao} size={28} />
                    <span style={{ marginLeft: 8 }}>{soSao ? `${soSao}/5 sao` : 'Chọn số sao'}</span>
                  </div>
                  <textarea
                    rows={3}
                    maxLength={2000}
                    placeholder="Chia sẻ cảm nhận về chuyến đi (không bắt buộc)"
                    value={noiDung}
                    onChange={(e) => setNoiDung(e.target.value)}
                    style={{ padding: 10, borderRadius: 8, border: '1px solid #ddd', font: 'inherit' }}
                  />
                  <button type="submit" className="txn-back-btn" disabled={cancelling}
                    style={{ border: 'none', cursor: 'pointer', justifySelf: 'start' }}>
                    Gửi đánh giá
                  </button>
                </form>
              )}
            </div>
          </>
        )}

        {/* Nút quay lại + huỷ đơn */}
        <div className="txn-actions" style={{ gap: 12 }}>
          <Link to="/history" className="txn-back-btn">
            ← Quay lại lịch sử
          </Link>
          {booking.trang_thai === 'CHO_THANH_TOAN' && booking.phuong_thuc_tt === 'VNPAY' && (
            <button
              className="txn-back-btn"
              style={{ background: '#005BAA', border: 'none', cursor: 'pointer' }}
              onClick={handlePay}
              disabled={cancelling}
            >
              Thanh toán VNPay
            </button>
          )}
          {huyDuoc && (
            <button
              className="txn-back-btn"
              style={{ background: 'var(--red, #e53935)', border: 'none', cursor: 'pointer' }}
              onClick={handleCancel}
              disabled={cancelling}
            >
              {cancelling ? 'Đang xử lý...' : 'Huỷ đơn'}
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

export default TransactionDetailPage;
