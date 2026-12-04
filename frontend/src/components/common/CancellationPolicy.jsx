import React, { useEffect, useState } from 'react';
import { getCancellationPolicy } from '../../services/bookingService';
import { formatCurrency } from '../../data/mockData';

const addDays = (isoDate, days) => {
  if (!isoDate) return '';
  const date = new Date(`${isoDate}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() - days);
  return date.toLocaleDateString('vi-VN', { timeZone: 'UTC' });
};

const CancellationPolicy = ({ policy: initialPolicy, departureDate, holiday, fee }) => {
  const [policy, setPolicy] = useState(initialPolicy || null);

  useEffect(() => {
    if (!initialPolicy) getCancellationPolicy().then(setPolicy).catch(() => setPolicy(null));
  }, [initialPolicy]);

  if (!policy) return null;
  const kind = holiday ? 'LE_TET' : 'THUONG';
  const rows = policy[kind] || [];
  const free = rows.find((row) => row.ty_le_phi === 0);
  const deadline = free && departureDate ? addDays(departureDate, free.tu_ngay) : null;

  return (
    <section className="cancellation-policy">
      {departureDate && <p className="cancellation-badge">
        {deadline ? `Huỷ miễn phí trước ${deadline}` : 'Huỷ có phí'}
      </p>}
      {fee && <p>Nếu huỷ hôm nay: mất {fee.ty_le_phi}% ({formatCurrency(fee.phi_huy)}).</p>}
      <p>{holiday ? 'Đợt Lễ, Tết áp dụng bảng riêng.' : 'Đợt thường áp dụng chính sách thường.'}</p>
      <table><thead><tr><th>Thời điểm huỷ trước khởi hành</th><th>Phí huỷ</th></tr></thead>
        <tbody>{rows.map((row, index) => <tr key={`${row.tu_ngay}-${index}`}>
          <td>{row.den_ngay == null ? `Từ ${row.tu_ngay} ngày` :
            `${row.tu_ngay}–${row.den_ngay} ngày`}
            {departureDate && ` (mốc ${addDays(departureDate, row.tu_ngay)}`}
            {departureDate && row.den_ngay != null &&
              ` đến ${addDays(departureDate, row.den_ngay)})`}
            {departureDate && row.den_ngay == null && ')'}</td>
          <td>{row.ty_le_phi}%</td>
        </tr>)}</tbody></table>
    </section>
  );
};

export const CancellationBadge = ({ departure }) => {
  const [policy, setPolicy] = useState(null);
  useEffect(() => {
    getCancellationPolicy().then(setPolicy).catch(() => setPolicy(null));
  }, []);
  if (!departure || !policy) return null;
  const rows = policy[departure.holiday ? 'LE_TET' : 'THUONG'] || [];
  const free = rows.find((row) => row.ty_le_phi === 0);
  const badge = free
    ? `Huỷ miễn phí trước ${addDays(departure.date, free.tu_ngay)}`
    : 'Huỷ có phí';
  return <span className="cancellation-badge">{badge}</span>;
};

export default CancellationPolicy;
