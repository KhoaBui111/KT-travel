import React, { useEffect, useRef, useState } from 'react';
import { FiCheckCircle, FiAlertCircle, FiInfo, FiX } from 'react-icons/fi';
import { _ganHost } from './feedback';
import './FeedbackHost.css';

/**
 * FeedbackHost - gắn 1 lần trong App. Vẽ:
 *  - toast (thông báo nhỏ góc phải, tự tắt)  <- notify.success / error / info
 *  - hộp thoại xác nhận / nhập chữ          <- confirmDialog / promptDialog
 * Xem cách dùng trong ./feedback.js
 */
const ICON = {
  success: <FiCheckCircle size={20} />,
  error: <FiAlertCircle size={20} />,
  info: <FiInfo size={20} />,
};

let soThuTu = 0;

const FeedbackHost = () => {
  const [toasts, setToasts] = useState([]);
  const [hopThoai, setHopThoai] = useState(null); // { kieu, title, message, ..., resolve }
  const [giaTri, setGiaTri] = useState('');
  const oNhapRef = useRef(null);
  const nutOkRef = useRef(null);

  const tatToast = (id) => setToasts((ds) => ds.filter((t) => t.id !== id));

  useEffect(() => {
    _ganHost({
      themToast: ({ loai, noiDung, thoiGian }) => {
        const id = ++soThuTu;
        setToasts((ds) => [...ds.slice(-3), { id, loai, noiDung }]); // tối đa 4 cái
        setTimeout(() => tatToast(id), thoiGian);
      },
      moHopThoai: (opts) => {
        setGiaTri(opts.defaultValue || '');
        setHopThoai(opts);
      },
    });
    return () => _ganHost(null);
  }, []);

  // Mở hộp thoại -> đặt con trỏ vào ô nhập (prompt) hoặc nút OK (confirm)
  useEffect(() => {
    if (!hopThoai) return;
    const t = setTimeout(() => (oNhapRef.current || nutOkRef.current)?.focus(), 30);
    return () => clearTimeout(t);
  }, [hopThoai]);

  const dong = (ketQua) => {
    if (!hopThoai) return;
    hopThoai.resolve(ketQua);
    setHopThoai(null);
  };
  const huy = () => dong(hopThoai?.kieu === 'prompt' ? null : false);
  const dongY = () => dong(hopThoai?.kieu === 'prompt' ? giaTri : true);

  const onKeyDown = (e) => {
    if (e.key === 'Escape') huy();
    if (e.key === 'Enter' && !(hopThoai?.multiline && e.target.tagName === 'TEXTAREA')) {
      e.preventDefault();
      dongY();
    }
  };

  return (
    <>
      <div className="fb-toasts" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`fb-toast fb-toast-${t.loai}`} role="status">
            <span className="fb-toast-icon">{ICON[t.loai]}</span>
            <span className="fb-toast-text">{t.noiDung}</span>
            <button className="fb-toast-close" onClick={() => tatToast(t.id)} aria-label="Đóng">
              <FiX size={16} />
            </button>
          </div>
        ))}
      </div>

      {hopThoai && (
        <div className="fb-overlay" onMouseDown={huy}>
          <div
            className="fb-dialog"
            role="dialog"
            aria-modal="true"
            onMouseDown={(e) => e.stopPropagation()}
            onKeyDown={onKeyDown}
          >
            {hopThoai.title && <h3 className="fb-dialog-title">{hopThoai.title}</h3>}
            {hopThoai.message && <p className="fb-dialog-message">{hopThoai.message}</p>}
            {hopThoai.kieu === 'prompt' &&
              (hopThoai.multiline ? (
                <textarea
                  ref={oNhapRef}
                  className="fb-dialog-input"
                  rows={3}
                  value={giaTri}
                  placeholder={hopThoai.placeholder}
                  onChange={(e) => setGiaTri(e.target.value)}
                />
              ) : (
                <input
                  ref={oNhapRef}
                  className="fb-dialog-input"
                  value={giaTri}
                  placeholder={hopThoai.placeholder}
                  onChange={(e) => setGiaTri(e.target.value)}
                />
              ))}
            <div className="fb-dialog-actions">
              <button className="fb-btn fb-btn-cancel" onClick={huy}>
                {hopThoai.cancelText || 'Huỷ'}
              </button>
              <button
                ref={nutOkRef}
                className={`fb-btn ${hopThoai.danger ? 'fb-btn-danger' : 'fb-btn-ok'}`}
                onClick={dongY}
              >
                {hopThoai.confirmText || 'Đồng ý'}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};

export default FeedbackHost;
