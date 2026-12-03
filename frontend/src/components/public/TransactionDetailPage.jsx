import React, { useEffect, useState } from 'react';
import { useParams, Link, Navigate } from 'react-router-dom';
import { FiChevronRight } from 'react-icons/fi';
import Header from '../common/Header';
import {
  getBooking,
  previewCancel,
  cancelBooking,
  startVnpayPayment,
  reviewBooking,
} from '../../services/bookingService';
import { formatCurrency } from '../../data/mockData';
import { formatNgayGio } from '../../utils/tripFormatters';
import StarRating from '../common/StarRating';
import { notify, confirmDialog, promptDialog } from '../common/feedback';
import ElectronicTicket from './ElectronicTicket';
import './TransactionDetailPage.css';

/**
 * TransactionDetailPage - Chi tiết 1 đơn đặt tour (Vé điện tử) + huỷ / thanh toán / đánh giá
 */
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
      notify.error(err.message);
    } finally {
      setCancelling(false);
    }
  };

  const handlePay = async () => {
    setCancelling(true);
    try {
      await startVnpayPayment(booking.id);
    } catch (err) {
      notify.error(err.message);
      setCancelling(false);
    }
  };

  // Đánh giá: chỉ đơn HOÀN THÀNH, mỗi đơn 1 lần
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
        <div className="container txn-not-found">
          <h2>Đang tải...</h2>
        </div>
      </div>
    );
  }

  const huyDuoc = ['CHO_THANH_TOAN', 'DA_XAC_NHAN'].includes(booking.trang_thai);

  return (
    <div className="transaction-detail-page">
      <Header isLoggedIn={true} />

      <div className="container">
        <nav className="breadcrumb no-print">
          <Link to="/history" className="breadcrumb-link">Lịch sử đặt tour</Link>
          <FiChevronRight className="breadcrumb-sep" />
          <span className="breadcrumb-current">Vé điện tử #{booking.id}</span>
        </nav>

        <ElectronicTicket booking={booking} />

        {/* Đánh giá tour (đơn đã hoàn thành) */}
        {booking.trang_thai === 'HOAN_THANH' && (
          <div className="no-print">
            <h2 className="txn-detail-heading">Đánh giá chuyến đi</h2>
            <div className="txn-info-box" style={{ padding: 24 }}>
              {booking.danh_gia ? (
                <div>
                  <StarRating value={booking.danh_gia.so_sao} />
                  <span style={{ marginLeft: 8, color: '#888' }}>
                    {formatNgayGio(booking.danh_gia.ngay_danh_gia)}
                  </span>
                  {booking.danh_gia.noi_dung && (
                    <p style={{ marginBottom: 0, marginTop: 8 }}>{booking.danh_gia.noi_dung}</p>
                  )}
                </div>
              ) : (
                <form onSubmit={handleReview} style={{ display: 'grid', gap: 12 }}>
                  <div>
                    <StarRating value={soSao} onChange={setSoSao} size={28} />
                    <span style={{ marginLeft: 8 }}>
                      {soSao ? `${soSao}/5 sao` : 'Chọn số sao'}
                    </span>
                  </div>
                  <textarea
                    rows={3}
                    maxLength={2000}
                    placeholder="Chia sẻ cảm nhận về chuyến đi (không bắt buộc)"
                    value={noiDung}
                    onChange={(e) => setNoiDung(e.target.value)}
                    style={{ padding: 10, borderRadius: 8, border: '1px solid #ddd', font: 'inherit' }}
                  />
                  <button
                    type="submit"
                    className="txn-back-btn"
                    disabled={cancelling}
                    style={{ border: 'none', cursor: 'pointer', justifySelf: 'start' }}
                  >
                    Gửi đánh giá
                  </button>
                </form>
              )}
            </div>
          </div>
        )}

        {/* Nút thao tác */}
        <div className="txn-actions no-print" style={{ gap: 12, flexWrap: 'wrap' }}>
          <Link to="/history" className="txn-back-btn">
            ← Quay lại lịch sử
          </Link>
          {booking.trang_thai === 'CHO_THANH_TOAN' && booking.phuong_thuc_tt === 'VNPAY' && (
            <button
              type="button"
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
              type="button"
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
