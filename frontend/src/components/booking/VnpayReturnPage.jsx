import React, { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { FiCheckCircle, FiXCircle } from 'react-icons/fi';
import Header from '../common/Header';
import { formatCurrency } from '../../data/mockData';
import { verifyVnpayReturn, startVnpayPayment } from '../../services/bookingService';
import { notify } from '../common/feedback';
import './CompletionPage.css';

/**
 * VnpayReturnPage - VNPay trả khách về đây: /payment/vnpay-return?vnp_ResponseCode=..&vnp_SecureHash=..
 * KHÔNG tự tin vào tham số trên URL (khách sửa được) -> gửi nguyên cho backend kiểm tra chữ ký,
 * backend mới là nơi đổi trạng thái đơn.
 */
const VnpayReturnPage = () => {
  const { search } = useLocation();
  const [ketQua, setKetQua] = useState(null);
  const [loi, setLoi] = useState('');
  const daGoi = useRef(false); // React StrictMode gọi useEffect 2 lần khi dev

  useEffect(() => {
    if (daGoi.current) return;
    daGoi.current = true;
    verifyVnpayReturn(search).then(setKetQua).catch((err) => setLoi(err.message));
  }, [search]);

  const thanhCong = ketQua?.thanh_cong;

  return (
    <div className="completion-page">
      <Header isLoggedIn={true} />
      <div className="completion-container">
        {!ketQua && !loi && <p style={{ textAlign: 'center' }}>Đang kiểm tra kết quả thanh toán...</p>}

        {(ketQua || loi) && (
          <>
            <div className="completion-icon" style={thanhCong ? undefined : { color: '#e53935' }}>
              {thanhCong ? <FiCheckCircle /> : <FiXCircle />}
            </div>
            <h2 className="completion-title">
              {thanhCong ? 'THANH TOÁN THÀNH CÔNG' : 'THANH TOÁN CHƯA THÀNH CÔNG'}
            </h2>
            <p style={{ textAlign: 'center', marginTop: 0 }}>{loi || ketQua.thong_bao}</p>
          </>
        )}

        {ketQua?.hop_le && (
          <div className="completion-info-box">
            <div className="completion-info-row">
              <span className="completion-info-label">Mã đơn</span>
              <span className="completion-info-value">#{ketQua.ma_don}</span>
            </div>
            <div className="completion-info-row">
              <span className="completion-info-label">Số tiền</span>
              <span className="completion-info-value total-amount">{formatCurrency(ketQua.so_tien)}</span>
            </div>
          </div>
        )}

        <div style={{ display: 'flex', gap: 12, justifyContent: 'center', flexWrap: 'wrap' }}>
          {ketQua?.hop_le && !thanhCong && ketQua.trang_thai_don === 'CHO_THANH_TOAN' && (
            <button
              className="btn-go-home"
              onClick={() => startVnpayPayment(ketQua.ma_don).catch((err) => notify.error(err.message))}
            >
              Thanh toán lại
            </button>
          )}
          {ketQua?.hop_le && (
            <Link className="btn-go-home" to={`/transaction/${ketQua.ma_don}`} style={{ textDecoration: 'none' }}>
              Xem đơn
            </Link>
          )}
          <Link className="btn-go-home" to="/" style={{ textDecoration: 'none' }}>
            Về trang chủ
          </Link>
        </div>
      </div>
    </div>
  );
};

export default VnpayReturnPage;
