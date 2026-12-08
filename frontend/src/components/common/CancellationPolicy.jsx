import React, { useEffect, useState } from 'react';
import { getCancellationPolicy } from '../../services/bookingService';
import { formatCurrency } from '../../data/mockData';

const daysBefore = (isoDate, days) => {
  if (!isoDate) return '';
  const date = new Date(`${isoDate}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() - days);
  return date.toISOString().slice(0, 10);
};

const formatDate = (isoDate) => {
  if (!isoDate) return '';
  const [year, month, day] = isoDate.split('-');
  return `${day}/${month}/${year}`;
};

const todayVN = () => {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit',
  }).formatToParts(new Date());
  const values = Object.fromEntries(parts.map(({ type, value }) => [type, value]));
  return `${values.year}-${values.month}-${values.day}`;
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
  const deadlineISO = free && departureDate ? daysBefore(departureDate, free.tu_ngay) : null;
  const deadline = formatDate(deadlineISO);
  const today = todayVN();
  const freeExpired = deadlineISO && deadlineISO < today;

  return (
    <section className="cancellation-policy">
      {departureDate && <p className={`cancellation-badge${freeExpired ? ' expired' : ''}`}>
        {freeExpired ? 'Đã qua hạn huỷ miễn phí' :
          deadline ? `Huỷ miễn phí đến hết ${deadline}` : 'Huỷ có phí'}
      </p>}
      {fee && <p>Nếu huỷ hôm nay: mất {fee.ty_le_phi}% ({formatCurrency(fee.phi_huy)}).</p>}
      <p>{holiday ? 'Đợt Lễ, Tết áp dụng bảng riêng.' : 'Đợt thường áp dụng chính sách thường.'}</p>
      <table><thead><tr><th>Thời điểm huỷ trước khởi hành</th><th>Phí huỷ</th></tr></thead>
        <tbody>{rows.map((row, index) => {
          const latestISO = departureDate ? daysBefore(departureDate, row.tu_ngay) : null;
          const latestDate = formatDate(latestISO);
          const past = latestISO && latestISO < today;
          const dateRange = !departureDate ? '' : row.den_ngay == null
            ? ` (đến hết ${latestDate})`
            : ` (từ ${formatDate(daysBefore(departureDate, row.den_ngay))}` +
              ` đến ${latestDate})`;
          return <tr key={`${row.tu_ngay}-${index}`} className={past ? 'policy-row-past' : ''}>
            <td>{row.den_ngay == null ? `Từ ${row.tu_ngay} ngày` :
              `${row.tu_ngay}–${row.den_ngay} ngày`}{dateRange}</td>
            <td>{row.ty_le_phi}%</td>
          </tr>;
        })}</tbody></table>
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
  const deadlineISO = free ? daysBefore(departure.date, free.tu_ngay) : null;
  const expired = deadlineISO && deadlineISO < todayVN();
  const badge = free
    ? expired ? 'Đã qua hạn huỷ miễn phí' :
      `Huỷ miễn phí đến hết ${formatDate(deadlineISO)}`
    : 'Huỷ có phí';
  return <span className={`cancellation-badge${expired ? ' expired' : ''}`}>{badge}</span>;
};

export default CancellationPolicy;
