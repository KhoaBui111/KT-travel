import React, { useEffect, useState } from 'react';
import Sidebar from '../common/Sidebar';
import { formatCurrency } from '../../data/mockData';
import { FiDollarSign, FiShoppingCart, FiUsers } from 'react-icons/fi';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer
} from 'recharts';
import { getStats, TRANG_THAI_DON, PHUONG_THUC_TT } from '../../services/bookingService';
import './DashboardPage.css';

/**
 * DashboardPage - Thống kê doanh thu (dữ liệu thật)
 * GET /api/bookings/stats/?tu=YYYY-MM-DD&den=YYYY-MM-DD   (chỉ QUAN_TRI)
 *   Doanh thu thuần = tiền thu (thanh_toan thành công) - tiền hoàn (đơn huỷ)
 */
// Ngày theo giờ máy người dùng (KHÔNG dùng toISOString vì nó đổi sang UTC, lệch 7 tiếng)
const ymd = (d) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const KHOANG_NHANH = {
  '12 tháng': () => {
    const d = new Date();
    return { tu: ymd(new Date(d.getFullYear(), d.getMonth() - 11, 1)), den: ymd(d) };
  },
  'Năm nay': () => ({ tu: `${new Date().getFullYear()}-01-01`, den: ymd(new Date()) }),
  'Tháng này': () => {
    const d = new Date();
    return { tu: ymd(new Date(d.getFullYear(), d.getMonth(), 1)), den: ymd(d) };
  },
};

const rutGon = (v) => {
  if (Math.abs(v) >= 1e9) return `${(v / 1e9).toFixed(1)}B`;
  if (Math.abs(v) >= 1e6) return `${(v / 1e6).toFixed(0)}M`;
  return v;
};
const tenThang = (k) => `T${Number(k.slice(5))}/${k.slice(2, 4)}`; // "2026-12" -> "T12/26"

const DashboardPage = () => {
  const [khoang, setKhoang] = useState(KHOANG_NHANH['12 tháng']());
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    setError('');
    getStats(khoang).then(setData).catch((err) => setError(err.message));
  }, [khoang]);

  const doiNgay = (truong) => (e) => setKhoang((k) => ({ ...k, [truong]: e.target.value }));

  return (
    <div className="admin-layout">
      <Sidebar />
      <main className="admin-main">
        <h1 className="dashboard-title">Thống kê doanh thu</h1>

        {/* Chọn khoảng thời gian */}
        <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap', marginBottom: 20 }}>
          <label>Từ <input type="date" value={khoang.tu} onChange={doiNgay('tu')} /></label>
          <label>Đến <input type="date" value={khoang.den} onChange={doiNgay('den')} /></label>
          {Object.entries(KHOANG_NHANH).map(([ten, tinh]) => (
            <button key={ten} type="button" className="btn-detail-blue" onClick={() => setKhoang(tinh())}>
              {ten}
            </button>
          ))}
        </div>

        {error && <p style={{ color: '#e53935' }}>{error}</p>}
        {!data && !error && <p>Đang tải...</p>}

        {data && (
          <>
            {/* Stat Cards */}
            <div className="stat-cards-grid">
              <div className="stat-card stat-card--pink">
                <div className="stat-card__content">
                  <p className="stat-card__label">Doanh thu thuần</p>
                  <h2 className="stat-card__value">{formatCurrency(data.doanh_thu)}</h2>
                  <small>Thu {formatCurrency(data.tien_thu)} · Hoàn {formatCurrency(data.tien_hoan)}</small>
                </div>
                <div className="stat-card__icon"><FiDollarSign size={32} /></div>
              </div>
              <div className="stat-card stat-card--blue">
                <div className="stat-card__content">
                  <p className="stat-card__label">Số đơn đặt</p>
                  <h2 className="stat-card__value">{data.so_don}</h2>
                  <small>
                    {Object.entries(data.theo_trang_thai)
                      .map(([ma, n]) => `${TRANG_THAI_DON[ma]?.label || ma}: ${n}`)
                      .join(' · ') || 'Chưa có đơn'}
                  </small>
                </div>
                <div className="stat-card__icon"><FiShoppingCart size={32} /></div>
              </div>
              <div className="stat-card stat-card--teal">
                <div className="stat-card__content">
                  <p className="stat-card__label">Số khách (không tính đơn huỷ)</p>
                  <h2 className="stat-card__value">{data.so_khach}</h2>
                </div>
                <div className="stat-card__icon"><FiUsers size={32} /></div>
              </div>
            </div>

            {/* Biểu đồ theo tháng */}
            <div className="chart-container">
              <h3 className="chart-title">Doanh thu theo tháng</h3>
              <ResponsiveContainer width="100%" height={350}>
                <BarChart data={data.theo_thang} margin={{ top: 10, right: 30, left: 20, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
                  <XAxis dataKey="thang" tickFormatter={tenThang} tick={{ fontSize: 13, fill: '#555' }} />
                  <YAxis tickFormatter={rutGon} tick={{ fontSize: 12, fill: '#555' }} />
                  <Tooltip
                    formatter={(v) => formatCurrency(v)}
                    labelFormatter={(k) => `Tháng ${tenThang(k).slice(1)}`}
                    contentStyle={{ borderRadius: 8, border: 'none', boxShadow: '0 2px 8px rgba(0,0,0,0.1)' }}
                  />
                  <Legend />
                  <Bar dataKey="doanh_thu" fill="#2196F3" radius={[6, 6, 0, 0]} name="Doanh thu thuần" />
                  <Bar dataKey="tien_hoan" fill="#E53935" radius={[6, 6, 0, 0]} name="Tiền hoàn" />
                </BarChart>
              </ResponsiveContainer>
            </div>

            {/* Top tour + phương thức thanh toán */}
            <div className="chart-container">
              <h3 className="chart-title">Top tour theo tiền thu</h3>
              {data.top_tour.length === 0 ? (
                <p>Chưa có giao dịch thành công trong khoảng này.</p>
              ) : (
                <table className="customer-tour-table" style={{ width: '100%' }}>
                  <thead>
                    <tr><th>#</th><th>Tour</th><th>Số đơn đã thu tiền</th><th>Tiền thu</th></tr>
                  </thead>
                  <tbody>
                    {data.top_tour.map((t, i) => (
                      <tr key={t.ma_tour}>
                        <td>{i + 1}</td>
                        <td>{t.ten_tour}</td>
                        <td>{t.so_don}</td>
                        <td>{formatCurrency(t.tien_thu)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              <p style={{ marginTop: 16 }}>
                <strong>Theo phương thức: </strong>
                {Object.entries(data.theo_phuong_thuc)
                  .map(([ma, tien]) => `${PHUONG_THUC_TT[ma] || ma}: ${formatCurrency(tien)}`)
                  .join(' · ') || '—'}
              </p>
            </div>
          </>
        )}
      </main>
    </div>
  );
};

export default DashboardPage;
