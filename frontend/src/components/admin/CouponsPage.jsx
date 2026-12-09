import React, { useEffect, useMemo, useState } from 'react';
import Sidebar from '../common/Sidebar';
import {
  createCoupon,
  getCouponOrders,
  listCoupons,
  updateCoupon,
} from '../../services/authService';
import { errorMessages } from '../../services/tourService';
import { notify } from '../common/feedback';
import './CouponsPage.css';

const EMPTY = {
  ma: '',
  loai: 'PHAN_TRAM',
  gia_tri: '',
  giam_toi_da: '',
  don_toi_thieu: '0',
  ngay_bat_dau: '',
  ngay_ket_thuc: '',
  so_luot_toi_da: '',
  trang_thai: 'HOAT_DONG',
};

const money = (value) => `${Number(value || 0).toLocaleString('vi-VN')}đ`;

const formatDate = (value) => {
  if (!value) return '—';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString('vi-VN');
};

const errorsFrom = (error) => {
  const messages = errorMessages(error);
  return messages.length ? messages : [error?.message || 'Không thể hoàn tất yêu cầu.'];
};

const CouponsPage = () => {
  const [coupons, setCoupons] = useState([]);
  const [form, setForm] = useState(EMPTY);
  const [editing, setEditing] = useState(null);
  const [formOpen, setFormOpen] = useState(false);
  const [search, setSearch] = useState('');
  const [errors, setErrors] = useState([]);
  const [pageError, setPageError] = useState('');
  const [loading, setLoading] = useState(true);
  const [detailCoupon, setDetailCoupon] = useState(null);
  const [orders, setOrders] = useState([]);
  const [ordersLoading, setOrdersLoading] = useState(false);
  const [ordersError, setOrdersError] = useState('');

  const load = async () => {
    setLoading(true);
    setPageError('');
    try {
      const rows = await listCoupons();
      setCoupons(Array.isArray(rows) ? rows : []);
    } catch (error) {
      setPageError(errorsFrom(error).join(' '));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const filtered = useMemo(() => {
    const query = search.trim().toLocaleLowerCase('vi');
    if (!query) return coupons;
    return coupons.filter((coupon) => coupon.ma.toLocaleLowerCase('vi').includes(query));
  }, [coupons, search]);

  const existingCode = useMemo(() => {
    const value = form.ma.trim().toUpperCase();
    if (!value) return false;
    return coupons.some(
      (coupon) =>
        coupon.ma.toUpperCase() === value && coupon.ma_giam_gia !== editing
    );
  }, [coupons, editing, form.ma]);

  const openCreate = () => {
    setEditing(null);
    setForm({ ...EMPTY });
    setErrors([]);
    setFormOpen(true);
  };

  const edit = (coupon) => {
    setEditing(coupon.ma_giam_gia);
    setForm({
      ma: coupon.ma,
      loai: coupon.loai,
      gia_tri: String(coupon.gia_tri),
      giam_toi_da: coupon.giam_toi_da ?? '',
      don_toi_thieu: String(coupon.don_toi_thieu ?? 0),
      ngay_bat_dau: coupon.ngay_bat_dau,
      ngay_ket_thuc: coupon.ngay_ket_thuc,
      so_luot_toi_da: coupon.so_luot_toi_da ?? '',
      trang_thai: coupon.trang_thai,
    });
    setErrors([]);
    setFormOpen(true);
  };

  const change = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({
      ...current,
      [name]: name === 'ma' ? value.toUpperCase().slice(0, 40) : value,
    }));
  };

  const closeForm = () => {
    setFormOpen(false);
    setEditing(null);
    setErrors([]);
  };

  const submit = async (event) => {
    event.preventDefault();
    setErrors([]);
    const payload = {
      ...form,
      ma: form.ma.trim().toUpperCase(),
      gia_tri: Number(form.gia_tri),
      don_toi_thieu: Number(form.don_toi_thieu || 0),
      giam_toi_da: form.loai === 'SO_TIEN' || form.giam_toi_da === ''
        ? null
        : Number(form.giam_toi_da),
      so_luot_toi_da: form.so_luot_toi_da === '' ? null : Number(form.so_luot_toi_da),
    };

    try {
      if (editing) await updateCoupon(editing, payload);
      else await createCoupon(payload);
      notify.success(editing ? 'Đã cập nhật mã giảm giá.' : 'Đã tạo mã giảm giá.');
      closeForm();
      await load();
    } catch (error) {
      setErrors(errorsFrom(error));
    }
  };

  const toggle = async (coupon) => {
    const trang_thai = coupon.trang_thai === 'HOAT_DONG' ? 'TAM_DUNG' : 'HOAT_DONG';
    try {
      await updateCoupon(coupon.ma_giam_gia, { trang_thai });
      notify.success(trang_thai === 'TAM_DUNG' ? 'Đã tạm dừng mã.' : 'Đã kích hoạt mã.');
      await load();
    } catch (error) {
      setPageError(errorsFrom(error).join(' '));
    }
  };

  const showDetails = async (coupon) => {
    setDetailCoupon(coupon);
    setOrders([]);
    setOrdersError('');
    setOrdersLoading(true);
    try {
      const rows = await getCouponOrders(coupon.ma_giam_gia);
      setOrders(Array.isArray(rows) ? rows : []);
    } catch (error) {
      setOrdersError(errorsFrom(error).join(' '));
    } finally {
      setOrdersLoading(false);
    }
  };

  return (
    <div className="admin-layout">
      <Sidebar />
      <main className="admin-main coupons-page">
        <div className="coupons-header">
          <div>
            <h1 className="page-title">Quản lý mã giảm giá</h1>
            <p className="coupons-count">Có {coupons.length} mã</p>
          </div>
          <button type="button" className="coupon-button coupon-button-create" onClick={openCreate}>
            + Tạo mã mới
          </button>
        </div>

        <section className="coupon-list-card" aria-label="Mã giảm giá đã tạo">
          <div className="coupon-list-toolbar">
            <h2>Mã giảm giá hiện có</h2>
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Tìm mã…"
              aria-label="Tìm mã giảm giá"
            />
          </div>
          {pageError && <div className="coupon-alert" role="alert">{pageError}</div>}
          <div className="coupon-table-scroll">
            <table className="coupon-table">
              <thead>
                <tr>
                  <th>Mã</th>
                  <th>Giá trị</th>
                  <th>Đơn tối thiểu</th>
                  <th>Thời hạn</th>
                  <th>Lượt dùng</th>
                  <th>Trạng thái</th>
                  <th>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {loading && <tr><td colSpan="7" className="coupon-empty">Đang tải...</td></tr>}
                {!loading && filtered.length === 0 && (
                  <tr><td colSpan="7" className="coupon-empty">
                    {coupons.length ? 'Không tìm thấy mã phù hợp.' : 'Chưa có mã giảm giá nào.'}
                  </td></tr>
                )}
                {!loading && filtered.map((coupon) => (
                  <tr key={coupon.ma_giam_gia}>
                    <td className="coupon-code">{coupon.ma}</td>
                    <td>{coupon.loai === 'PHAN_TRAM'
                      ? `${Number(coupon.gia_tri).toLocaleString('vi-VN')}%`
                      : money(coupon.gia_tri)}</td>
                    <td>{money(coupon.don_toi_thieu)}</td>
                    <td>{formatDate(coupon.ngay_bat_dau)} – {formatDate(coupon.ngay_ket_thuc)}</td>
                    <td>{coupon.so_luot_da_dung}/{coupon.so_luot_toi_da ?? '∞'}</td>
                    <td>
                      <span className={`coupon-status ${coupon.trang_thai === 'HOAT_DONG'
                        ? 'is-active' : 'is-paused'}`}>
                        {coupon.trang_thai === 'HOAT_DONG' ? 'Hoạt động' : 'Tạm dừng'}
                      </span>
                    </td>
                    <td className="coupon-actions">
                      <button type="button" className="coupon-button coupon-button-detail"
                        onClick={() => showDetails(coupon)}>Chi tiết</button>
                      <button type="button" className="coupon-button coupon-button-edit"
                        onClick={() => edit(coupon)}>Sửa</button>
                      <button type="button" className="coupon-button coupon-button-toggle"
                        onClick={() => toggle(coupon)}>
                        {coupon.trang_thai === 'HOAT_DONG' ? 'Tạm dừng' : 'Kích hoạt'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {formOpen && (
          <div className="coupon-modal-overlay" onMouseDown={closeForm}>
            <section className="coupon-form-card" role="dialog" aria-modal="true"
              aria-labelledby="coupon-form-title" onMouseDown={(event) => event.stopPropagation()}>
              <div className="coupon-modal-header">
                <h2 id="coupon-form-title">{editing ? 'Sửa mã giảm giá' : 'Tạo mã giảm giá'}</h2>
                <button type="button" className="coupon-close" onClick={closeForm}
                  aria-label="Đóng">×</button>
              </div>
              {errors.length > 0 && (
                <div className="coupon-alert" role="alert">
                  {errors.map((message, index) => <div key={`${index}-${message}`}>{message}</div>)}
                </div>
              )}
              <form className="coupon-form-grid" onSubmit={submit}>
                <label className="coupon-field">
                  <span>Mã</span>
                  <input name="ma" maxLength="40" required value={form.ma} onChange={change}
                    placeholder="VD: HÈ2027" />
                  <small>Tự chuyển chữ hoa, tối đa 40 ký tự.</small>
                  {existingCode && (
                    <small className="coupon-duplicate-hint">⚠️ Mã này đã tồn tại</small>
                  )}
                </label>
                <label className="coupon-field">
                  <span>Loại</span>
                  <select name="loai" value={form.loai} onChange={change}>
                    <option value="PHAN_TRAM">Phần trăm</option>
                    <option value="SO_TIEN">Số tiền</option>
                  </select>
                  <small>Chọn cách tính giá trị giảm.</small>
                </label>
                <label className="coupon-field">
                  <span>Giá trị</span>
                  <div className="coupon-suffix-input">
                    <input name="gia_tri" type="number" min={form.loai === 'PHAN_TRAM' ? 1 : 1000}
                      max={form.loai === 'PHAN_TRAM' ? 100 : undefined} required
                      value={form.gia_tri} onChange={change} />
                    <span>{form.loai === 'PHAN_TRAM' ? '%' : 'đ'}</span>
                  </div>
                  <small>
                    {form.loai === 'PHAN_TRAM' ? 'Từ 1 đến 100%.' : 'Tối thiểu 1.000đ.'}
                  </small>
                </label>
                {form.loai === 'PHAN_TRAM' && (
                  <label className="coupon-field">
                    <span>Giảm tối đa</span>
                    <div className="coupon-suffix-input">
                      <input name="giam_toi_da" type="number" min="1"
                        value={form.giam_toi_da} onChange={change} />
                      <span>đ</span>
                    </div>
                    <small>Để trống nếu không giới hạn số tiền giảm.</small>
                  </label>
                )}
                <label className="coupon-field">
                  <span>Đơn tối thiểu</span>
                  <div className="coupon-suffix-input">
                    <input name="don_toi_thieu" type="number" min="0" required
                      value={form.don_toi_thieu} onChange={change} />
                    <span>đ</span>
                  </div>
                  <small>Giá trị đơn tối thiểu để áp dụng mã.</small>
                </label>
                <label className="coupon-field">
                  <span>Bắt đầu</span>
                  <input name="ngay_bat_dau" type="date" required
                    value={form.ngay_bat_dau} onChange={change} />
                  <small>Ngày đầu tiên mã có hiệu lực.</small>
                </label>
                <label className="coupon-field">
                  <span>Kết thúc</span>
                  <input name="ngay_ket_thuc" type="date" required
                    value={form.ngay_ket_thuc} onChange={change} />
                  <small>Ngày cuối cùng mã có hiệu lực.</small>
                </label>
                <label className="coupon-field">
                  <span>Lượt tối đa</span>
                  <input name="so_luot_toi_da" type="number" min="1"
                    value={form.so_luot_toi_da} onChange={change} />
                  <small>Để trống = không giới hạn.</small>
                </label>
                <div className="coupon-form-actions">
                  <button type="button" className="coupon-button coupon-button-cancel"
                    onClick={closeForm}>Huỷ</button>
                  <button type="submit" className="coupon-button coupon-button-create">
                    {editing ? 'Lưu thay đổi' : 'Tạo mã'}
                  </button>
                </div>
              </form>
            </section>
          </div>
        )}

        {detailCoupon && (
          <div className="coupon-modal-overlay" onMouseDown={() => setDetailCoupon(null)}>
            <section className="coupon-detail-card" role="dialog" aria-modal="true"
              aria-labelledby="coupon-detail-title"
              onMouseDown={(event) => event.stopPropagation()}>
              <div className="coupon-modal-header">
                <h2 id="coupon-detail-title">Chi tiết mã {detailCoupon.ma}</h2>
                <button type="button" className="coupon-close" onClick={() => setDetailCoupon(null)}
                  aria-label="Đóng">×</button>
              </div>
              <dl className="coupon-detail-grid">
                <div><dt>ID</dt><dd>{detailCoupon.ma_giam_gia}</dd></div>
                <div>
                  <dt>Loại</dt>
                  <dd>{detailCoupon.loai === 'PHAN_TRAM' ? 'Phần trăm' : 'Số tiền'}</dd>
                </div>
                <div><dt>Giá trị</dt><dd>{detailCoupon.loai === 'PHAN_TRAM'
                  ? `${detailCoupon.gia_tri}%` : money(detailCoupon.gia_tri)}</dd></div>
                <div><dt>Giảm tối đa</dt><dd>{detailCoupon.giam_toi_da == null
                  ? 'Không giới hạn' : money(detailCoupon.giam_toi_da)}</dd></div>
                <div><dt>Đơn tối thiểu</dt><dd>{money(detailCoupon.don_toi_thieu)}</dd></div>
                <div>
                  <dt>Thời hạn</dt>
                  <dd>{formatDate(detailCoupon.ngay_bat_dau)} – {' '}
                    {formatDate(detailCoupon.ngay_ket_thuc)}</dd>
                </div>
                <div><dt>Lượt đã dùng</dt><dd>{detailCoupon.so_luot_da_dung}</dd></div>
                <div>
                  <dt>Lượt tối đa</dt>
                  <dd>{detailCoupon.so_luot_toi_da ?? 'Không giới hạn'}</dd>
                </div>
                <div>
                  <dt>Trạng thái</dt>
                  <dd>{detailCoupon.trang_thai === 'HOAT_DONG' ? 'Hoạt động' : 'Tạm dừng'}</dd>
                </div>
                <div><dt>Ngày tạo</dt><dd>{formatDate(detailCoupon.ngay_tao)}</dd></div>
              </dl>
              <h3 className="coupon-orders-title">Đơn đã sử dụng mã</h3>
              {ordersError && <div className="coupon-alert" role="alert">{ordersError}</div>}
              {ordersLoading ? <p>Đang tải đơn hàng...</p> : (
                <div className="coupon-table-scroll">
                  <table className="coupon-table coupon-orders-table">
                    <thead>
                      <tr><th>Mã đơn</th><th>Email khách</th><th>Ngày đặt</th><th>Tiền giảm</th></tr>
                    </thead>
                    <tbody>
                      {orders.length === 0 && <tr><td colSpan="4" className="coupon-empty">
                        Chưa có đơn nào sử dụng mã này.
                      </td></tr>}
                      {orders.map((order) => (
                        <tr key={order.ma_don}>
                          <td>#{order.ma_don}</td>
                          <td>{order.email_khach}</td>
                          <td>{formatDate(order.ngay_dat)}</td>
                          <td>{money(order.so_tien_giam)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
        )}
      </main>
    </div>
  );
};

export default CouponsPage;
