import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { FiArrowLeft } from 'react-icons/fi';
import Sidebar from '../common/Sidebar';
import { formatCurrency } from '../../data/mockData';
import {
  getBooking,
  confirmPayment,
  completeBooking,
  previewCancel,
  cancelBooking,
  deleteReview,
  confirmRefund,
  TRANG_THAI_DON,
  PHUONG_THUC_TT
} from '../../services/bookingService';
import {
  formatGio,
  PHUONG_THUC_HOAN,
  TRANG_THAI_HOAN,
} from '../../utils/tripFormatters';
import StarRating from '../common/StarRating';
import { notify, confirmDialog, promptDialog } from '../common/feedback';
import '../public/TransactionDetailPage.css'; // class màu trạng thái (status-*)
import './CustomerDetailPage.css';

/**
 * CustomerDetailPage - Admin xem 1 đơn đặt tour và xử lý:
 *  - Xác nhận đã thu tiền (chuyển khoản / tại văn phòng)  POST /bookings/<id>/confirm-payment/
 *  - Đánh dấu hoàn thành (tour đã khởi hành)              POST /bookings/<id>/complete/
 *  - Huỷ đơn (tính phí theo chinh_sach_huy, trả chỗ)       POST /bookings/<id>/cancel/
 */
const ngay = (iso) => (iso ? new Date(iso).toLocaleDateString('vi-VN') : '—');
const ngayGio = (iso) =>
  iso ? new Date(iso).toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit', year: 'numeric' }) : '—';
const GIOI_TINH = { NAM: 'Nam', NU: 'Nữ', KHAC: 'Khác' };
const TT_THANH_TOAN = { DANG_XU_LY: 'Đang xử lý', THANH_CONG: 'Thành công', THAT_BAI: 'Thất bại' };

const Muc = ({ nhan, children, className = '' }) => (
  <div className="detail-item">
    <span className="detail-label">{nhan}</span>
    <span className={`detail-value ${className}`}>{children}</span>
  </div>
);

const CustomerDetailPage = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const [booking, setBooking] = useState(null);
  const [error, setError] = useState('');
  const [dangXuLy, setDangXuLy] = useState(false);
  const [refundModalOpen, setRefundModalOpen] = useState(false);
  const [refundMethod, setRefundMethod] = useState('CHUYEN_KHOAN');
  const [refundTxnCode, setRefundTxnCode] = useState('');

  useEffect(() => {
    getBooking(id).then(setBooking).catch((err) => setError(err.message));
  }, [id]);

  // Chạy 1 thao tác, cập nhật lại đơn từ kết quả backend trả về
  const thucHien = async (hanhDong, thongBao) => {
    setDangXuLy(true);
    try {
      setBooking(await hanhDong());
      notify.success(thongBao);
    } catch (err) {
      notify.error(err.message);
    } finally {
      setDangXuLy(false);
    }
  };

  const handleConfirm = async () => {
    const ma = await promptDialog({
      title: `Xác nhận đã thu ${formatCurrency(booking.tong_tien)} cho đơn #${booking.id}?`,
      message: 'Nhập mã giao dịch / số biên lai (không bắt buộc):',
      placeholder: 'Mã giao dịch / số biên lai',
      defaultValue: '',
    });
    if (ma === null) return; // bấm Huỷ
    thucHien(() => confirmPayment(booking.id, ma), 'Đã xác nhận thanh toán.');
  };

  const handleComplete = async () => {
    const ok = await confirmDialog({
      title: 'Hoàn thành tour?',
      message: `Đánh dấu đơn #${booking.id} đã HOÀN THÀNH tour?`,
      confirmText: 'Hoàn thành',
    });
    if (!ok) return;
    thucHien(() => completeBooking(booking.id), 'Đơn đã chuyển sang "Hoàn thành".');
  };

  const handleCancel = async () => {
    try {
      const phi = await previewCancel(booking.id);
      const thongTin = phi.da_thanh_toan
        ? `Phí huỷ ${phi.ty_le_phi}%: ${formatCurrency(phi.phi_huy)}\nHoàn cho khách: ${formatCurrency(phi.so_tien_hoan)}`
        : 'Đơn chưa thanh toán: huỷ miễn phí.';
      const ok = await confirmDialog({
        title: `Huỷ đơn #${booking.id}?`,
        message: thongTin,
        confirmText: 'Huỷ đơn',
        danger: true,
      });
      if (!ok) return;
      const lyDo =
        (await promptDialog({
          title: 'Lý do huỷ',
          placeholder: 'Nhập lý do huỷ',
          defaultValue: 'Quản trị viên huỷ',
        })) ?? '';
      thucHien(() => cancelBooking(booking.id, lyDo), 'Đã huỷ đơn, chỗ đã được trả lại.');
    } catch (err) {
      notify.error(err.message);
    }
  };

  const handleDeleteReview = async () => {
    const ok = await confirmDialog({
      title: 'Gỡ đánh giá?',
      message: 'Gỡ đánh giá này khỏi trang tour?',
      confirmText: 'Gỡ đánh giá',
      danger: true,
    });
    if (!ok) return;
    thucHien(async () => {
      await deleteReview(booking.id);
      return { ...booking, danh_gia: null };
    }, 'Đã gỡ đánh giá.');
  };

  const openRefundModal = () => {
    const original = booking.phuong_thuc_tt;
    setRefundMethod(original === 'VNPAY' ? 'VNPAY' :
      original === 'VAN_PHONG' ? 'TIEN_MAT' : 'CHUYEN_KHOAN');
    setRefundTxnCode('');
    setRefundModalOpen(true);
  };

  const handleConfirmRefund = async (e) => {
    e.preventDefault();
    setDangXuLy(true);
    try {
      await confirmRefund(booking.id, {
        phuong_thuc: refundMethod,
        ma_giao_dich: refundTxnCode,
      });
      const fresh = await getBooking(booking.id);
      setBooking(fresh);
      setRefundModalOpen(false);
      notify.success('Đã xác nhận hoàn tiền cho khách.');
    } catch (err) {
      notify.error(err.message);
    } finally {
      setDangXuLy(false);
    }
  };

  if (error || !booking) {
    return (
      <div className="admin-layout">
        <Sidebar />
        <main className="admin-main">
          <button className="btn-back" onClick={() => navigate(-1)}>
            <FiArrowLeft size={18} />
            Trở về
          </button>
          {error ? (
            <div className="not-found-box">
              <h2>Không tìm thấy đơn</h2>
              <p>{error}</p>
            </div>
          ) : (
            <p>Đang tải...</p>
          )}
        </main>
      </div>
    );
  }

  const tt = TRANG_THAI_DON[booking.trang_thai] || {};
  const choThanhToan = booking.trang_thai === 'CHO_THANH_TOAN';
  const daXacNhan = booking.trang_thai === 'DA_XAC_NHAN';
  const daKhoiHanh = new Date(booking.ngay_khoi_hanh) <= new Date();
  const hoanTien = booking.hoan_tien;
  const choHoanTien = hoanTien?.trang_thai === 'CHO_HOAN';
  const ttHoan = hoanTien
    ? TRANG_THAI_HOAN[hoanTien.trang_thai] || {
        label: hoanTien.trang_thai_hien_thi || hoanTien.trang_thai,
        className: hoanTien.trang_thai === 'DA_HOAN' ? 'refund-done' : 'refund-pending',
      }
    : null;
  const gioTapTrung = formatGio(booking.gio_tap_trung);

  return (
    <div className="admin-layout">
      <Sidebar />
      <main className="admin-main">
        <h1 className="page-title">Đơn đặt tour #{booking.id}</h1>

        <button className="btn-back" onClick={() => navigate(-1)}>
          <FiArrowLeft size={18} />
          Trở về
        </button>

        <div className="customer-detail-box">
          {/* Thao tác của admin */}
          <div className="detail-section" style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'center' }}>
            <span className={tt.className}>{tt.label}</span>
            {choThanhToan && (
              <button className="btn-detail-blue" onClick={handleConfirm} disabled={dangXuLy}>
                Xác nhận đã thu tiền
              </button>
            )}
            {daXacNhan && daKhoiHanh && (
              <button className="btn-detail-blue" onClick={handleComplete} disabled={dangXuLy}>
                Đánh dấu hoàn thành
              </button>
            )}
            {(choThanhToan || daXacNhan) && (
              <button className="btn-delete" onClick={handleCancel} disabled={dangXuLy}>
                Huỷ đơn
              </button>
            )}
            {choHoanTien && (
              <button className="btn-refund-confirm" onClick={openRefundModal} disabled={dangXuLy}>
                Đã hoàn tiền
              </button>
            )}
          </div>

          {/* Liên hệ */}
          <div className="detail-section">
            <h3 className="detail-section-title">Thông tin liên hệ</h3>
            <div className="detail-grid">
              <Muc nhan="Họ và tên">{booking.ho_ten_lien_he}</Muc>
              <Muc nhan="Số điện thoại">{booking.sdt_lien_he}</Muc>
              <Muc nhan="Email liên hệ">{booking.email_lien_he}</Muc>
              <Muc nhan="Tài khoản đặt">{booking.email_tai_khoan}</Muc>
              {booking.ghi_chu && <Muc nhan="Ghi chú">{booking.ghi_chu}</Muc>}
            </div>
          </div>

          {/* Tour + tiền */}
          <div className="detail-section">
            <h3 className="detail-section-title">Thông tin tour</h3>
            <div className="detail-grid">
              <Muc nhan="Tên tour">{booking.ten_tour}</Muc>
              <Muc nhan="Thời lượng">{booking.duration}</Muc>
              <Muc nhan="Khởi hành">{ngay(booking.ngay_khoi_hanh)} → {ngay(booking.ngay_ket_thuc)}</Muc>
              {gioTapTrung && <Muc nhan="Giờ tập trung">{gioTapTrung}</Muc>}
              {booking.diem_tap_trung && <Muc nhan="Điểm tập trung">{booking.diem_tap_trung}</Muc>}
              <Muc nhan="Số khách">
                {booking.so_nguoi_lon} người lớn, {booking.so_tre_em} trẻ em, {booking.so_em_be} em bé
              </Muc>
              <Muc nhan="Tổng tiền" className="detail-value--price">{formatCurrency(booking.tong_tien)}</Muc>
              <Muc nhan="Phương thức">{PHUONG_THUC_TT[booking.phuong_thuc_tt]}</Muc>
              <Muc nhan="Ngày đặt">{ngayGio(booking.ngay_dat)}</Muc>
              {choThanhToan && <Muc nhan="Giữ chỗ đến">{ngayGio(booking.han_giu_cho)}</Muc>}
              {booking.trang_thai === 'DA_HUY' && (
                <>
                  <Muc nhan="Ngày huỷ">{ngayGio(booking.ngay_huy)}</Muc>
                  <Muc nhan="Lý do huỷ">{booking.ly_do_huy || '—'}</Muc>
                  <Muc nhan="Phí huỷ">{formatCurrency(booking.phi_huy || 0)}</Muc>
                  <Muc nhan="Hoàn cho khách">{formatCurrency(booking.so_tien_hoan || 0)}</Muc>
                </>
              )}
            </div>
          </div>

          {/* Hoàn tiền (đơn đã huỷ có khoản hoàn) */}
          {hoanTien && (
            <div className="detail-section">
              <div className="refund-admin-head">
                <h3 className="detail-section-title" style={{ marginBottom: 0, borderBottom: 'none', paddingBottom: 0 }}>
                  Thông tin hoàn tiền
                </h3>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  {ttHoan && <span className={`refund-admin-badge ${ttHoan.className}`}>{ttHoan.label}</span>}
                  {choHoanTien && (
                    <button className="btn-refund-confirm" onClick={openRefundModal} disabled={dangXuLy}>
                      Đã hoàn tiền
                    </button>
                  )}
                </div>
              </div>
              <div className="detail-grid" style={{ marginTop: 14 }}>
                <Muc nhan="Số tiền hoàn" className="detail-value--price">
                  {formatCurrency(hoanTien.so_tien ?? booking.so_tien_hoan ?? 0)}
                </Muc>
                <Muc nhan="Cách hoàn">
                  {hoanTien.phuong_thuc
                    ? PHUONG_THUC_HOAN[hoanTien.phuong_thuc] || hoanTien.phuong_thuc
                    : 'Chưa xác nhận'}
                </Muc>
                <Muc nhan="Mã giao dịch hoàn" className="detail-value--code">
                  {hoanTien.ma_giao_dich || '—'}
                </Muc>
                <Muc nhan="Ngày hoàn">
                  {hoanTien.ngay_hoan ? ngayGio(hoanTien.ngay_hoan) : '—'}
                </Muc>
              </div>
            </div>
          )}

          {/* Hành khách */}
          <div className="detail-section">
            <h3 className="detail-section-title">Hành khách ({booking.hanh_khach.length})</h3>
            <div className="detail-grid">
              {booking.hanh_khach.map((hk) => (
                <Muc key={hk.ma_hk} nhan={`${hk.nhom} · ${ngay(hk.ngay_sinh)} · ${GIOI_TINH[hk.gioi_tinh] || '—'}`}>
                  {hk.ho_ten} — {hk.don_gia > 0 ? formatCurrency(hk.don_gia) : 'Miễn phí'}
                </Muc>
              ))}
            </div>
          </div>

          {/* Đánh giá của khách */}
          {booking.danh_gia && (
            <div className="detail-section">
              <h3 className="detail-section-title">Đánh giá của khách</h3>
              <p>
                <StarRating value={booking.danh_gia.so_sao} /> {booking.danh_gia.so_sao}/5 · {ngayGio(booking.danh_gia.ngay_danh_gia)}
              </p>
              {booking.danh_gia.noi_dung && <p>{booking.danh_gia.noi_dung}</p>}
              <button className="btn-delete" onClick={handleDeleteReview} disabled={dangXuLy}>
                Gỡ đánh giá
              </button>
            </div>
          )}

          {/* Lịch sử thanh toán */}
          <div className="detail-section">
            <h3 className="detail-section-title">Lịch sử thanh toán</h3>
            {booking.thanh_toan.length === 0 ? (
              <p>Chưa có giao dịch nào.</p>
            ) : (
              <div className="detail-grid">
                {booking.thanh_toan.map((t) => (
                  <Muc key={t.ma_tt} nhan={`${ngayGio(t.thoi_gian)} · ${PHUONG_THUC_TT[t.phuong_thuc]}`} className="detail-value--code">
                    {formatCurrency(t.so_tien)} · {TT_THANH_TOAN[t.trang_thai]}
                    {t.ma_giao_dich ? ` · ${t.ma_giao_dich}` : ''}
                  </Muc>
                ))}
              </div>
            )}
          </div>
        </div>

        {refundModalOpen && (
          <div
            className="refund-modal-overlay"
            onMouseDown={() => {
              if (!dangXuLy) setRefundModalOpen(false);
            }}
          >
            <div
              className="refund-modal"
              role="dialog"
              aria-modal="true"
              onMouseDown={(e) => e.stopPropagation()}
            >
              <h2 className="refund-modal-title">
                Xác nhận đã hoàn tiền — Đơn #{booking.id}
              </h2>
              <p className="refund-modal-amount">
                Số tiền hoàn cho khách:{' '}
                <strong>{formatCurrency(hoanTien?.so_tien ?? booking.so_tien_hoan ?? 0)}</strong>
              </p>

              <form onSubmit={handleConfirmRefund} className="refund-modal-form">
                <div className="refund-field">
                  <label htmlFor="refund-method">Cách hoàn tiền</label>
                  <select
                    id="refund-method"
                    value={refundMethod}
                    onChange={(e) => setRefundMethod(e.target.value)}
                    disabled={dangXuLy}
                  >
                    <option value="CHUYEN_KHOAN">Chuyển khoản</option>
                    <option value="VNPAY">Hoàn qua VNPay</option>
                    <option value="TIEN_MAT">Tiền mặt tại văn phòng</option>
                  </select>
                </div>

                <div className="refund-field">
                  <label htmlFor="refund-txn-code">Mã giao dịch / chứng từ hoàn</label>
                  <input
                    id="refund-txn-code"
                    type="text"
                    value={refundTxnCode}
                    onChange={(e) => setRefundTxnCode(e.target.value)}
                    placeholder="VD: FT261204123456"
                    disabled={dangXuLy}
                  />
                </div>

                <div className="refund-modal-actions">
                  <button
                    type="button"
                    className="btn-refund-cancel"
                    onClick={() => setRefundModalOpen(false)}
                    disabled={dangXuLy}
                  >
                    Huỷ
                  </button>
                  <button type="submit" className="btn-refund-confirm" disabled={dangXuLy}>
                    {dangXuLy ? 'Đang xử lý...' : 'Xác nhận đã hoàn tiền'}
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}
      </main>
    </div>
  );
};

export default CustomerDetailPage;
