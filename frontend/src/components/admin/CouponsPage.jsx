import React, { useEffect, useState } from 'react';
import Sidebar from '../common/Sidebar';
import { createCoupon, listCoupons, updateCoupon } from '../../services/authService';
import { notify } from '../common/feedback';

const EMPTY = {
  ma: '', loai: 'PHAN_TRAM', gia_tri: '', giam_toi_da: '', don_toi_thieu: '0',
  ngay_bat_dau: '', ngay_ket_thuc: '', so_luot_toi_da: '', trang_thai: 'HOAT_DONG',
};

const CouponsPage = () => {
  const [coupons, setCoupons] = useState([]);
  const [form, setForm] = useState(EMPTY);
  const [editing, setEditing] = useState(null);
  const [error, setError] = useState('');

  const load = () => listCoupons().then(setCoupons).catch((err) => setError(err.message));
  useEffect(() => { load(); }, []);

  const change = (event) => setForm({ ...form, [event.target.name]: event.target.value });
  const submit = async (event) => {
    event.preventDefault();
    const payload = { ...form, ma: form.ma.trim().toUpperCase() };
    ['giam_toi_da', 'so_luot_toi_da'].forEach((key) => {
      if (payload[key] === '') payload[key] = null;
    });
    try {
      if (editing) await updateCoupon(editing, payload);
      else await createCoupon(payload);
      setForm(EMPTY);
      setEditing(null);
      setError('');
      notify.success(editing ? 'Đã cập nhật mã giảm giá.' : 'Đã tạo mã giảm giá.');
      load();
    } catch (err) {
      setError(err.message);
    }
  };

  const edit = (coupon) => {
    setEditing(coupon.ma_giam_gia);
    setForm({ ...coupon, giam_toi_da: coupon.giam_toi_da || '',
      so_luot_toi_da: coupon.so_luot_toi_da || '' });
  };

  const toggle = async (coupon) => {
    const trang_thai = coupon.trang_thai === 'HOAT_DONG' ? 'TAM_DUNG' : 'HOAT_DONG';
    try {
      await updateCoupon(coupon.ma_giam_gia, { trang_thai });
      load();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="admin-layout"><Sidebar /><main className="admin-main">
      <h1 className="page-title">Quản lý mã giảm giá</h1>
      {error && <p role="alert">{error}</p>}
      <form onSubmit={submit} className="coupon-form">
        <h2>{editing ? 'Sửa mã' : 'Tạo mã mới'}</h2>
        <label>Mã<input name="ma" required value={form.ma} onChange={change} /></label>
        <label>Loại<select name="loai" value={form.loai} onChange={change}>
          <option value="PHAN_TRAM">Phần trăm</option><option value="SO_TIEN">Số tiền</option>
        </select></label>
        <label>Giá trị<input name="gia_tri" type="number" min="1" required
          value={form.gia_tri} onChange={change} /></label>
        <label>Giảm tối đa<input name="giam_toi_da" type="number" min="1"
          value={form.giam_toi_da} onChange={change} /></label>
        <label>Đơn tối thiểu<input name="don_toi_thieu" type="number" min="0" required
          value={form.don_toi_thieu} onChange={change} /></label>
        <label>Bắt đầu<input name="ngay_bat_dau" type="date" required
          value={form.ngay_bat_dau} onChange={change} /></label>
        <label>Kết thúc<input name="ngay_ket_thuc" type="date" required
          value={form.ngay_ket_thuc} onChange={change} /></label>
        <label>Lượt tối đa<input name="so_luot_toi_da" type="number" min="1"
          value={form.so_luot_toi_da} onChange={change} /></label>
        <button type="submit">{editing ? 'Lưu thay đổi' : 'Tạo mã'}</button>
        {editing && <button type="button" onClick={() => { setEditing(null); setForm(EMPTY); }}>
          Huỷ sửa</button>}
      </form>
      <div className="staff-table-wrapper"><table className="staff-table"><thead><tr>
        <th>Mã</th><th>Giá trị</th><th>Thời hạn</th><th>Lượt dùng</th><th>Trạng thái</th><th></th>
      </tr></thead><tbody>{coupons.map((coupon) => <tr key={coupon.ma_giam_gia}>
        <td>{coupon.ma}</td><td>{coupon.gia_tri} {coupon.loai === 'PHAN_TRAM' ? '%' : 'đ'}</td>
        <td>{coupon.ngay_bat_dau} – {coupon.ngay_ket_thuc}</td>
        <td>{coupon.so_luot_da_dung}/{coupon.so_luot_toi_da || '∞'}</td>
        <td>{coupon.trang_thai === 'HOAT_DONG' ? 'Hoạt động' : 'Tạm dừng'}</td>
        <td><button type="button" onClick={() => edit(coupon)}>Sửa</button>{' '}
          <button type="button" onClick={() => toggle(coupon)}>
            {coupon.trang_thai === 'HOAT_DONG' ? 'Tạm dừng' : 'Kích hoạt'}</button></td>
      </tr>)}</tbody></table></div>
    </main></div>
  );
};

export default CouponsPage;
