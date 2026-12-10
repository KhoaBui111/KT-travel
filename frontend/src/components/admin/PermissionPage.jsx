import React, { useEffect, useState } from 'react';
import { FaCrown, FaUser, FaLock } from 'react-icons/fa';
import { FiSearch } from 'react-icons/fi';
import Sidebar from '../common/Sidebar';
import {
  listPasswordRequests,
  listUsers,
  rejectPasswordRequest,
  resetUserPassword,
  updateUser,
} from '../../services/authService';
import { notify, confirmDialog, promptDialog } from '../common/feedback';
import './PermissionPage.css';

/**
 * PermissionPage - Admin quản lý tài khoản (dữ liệu thật trong bảng tai_khoan)
 *  GET   /api/auth/users/?q=..&vai_tro=..&trang_thai=..
 *  PATCH /api/auth/users/<id>/                {vai_tro} | {trang_thai}
 *  POST  /api/auth/users/<id>/reset-password/  -> mật khẩu tạm (hiện 1 lần)
 *  DELETE /api/auth/users/<id>/ {xac_nhan: email} -> xoá vĩnh viễn (chỉ khách CHƯA có đơn)
 * Backend chặn: khách gọi (403), tự khoá / tự hạ quyền chính mình (400).
 */
const PermissionPage = () => {
  const [ds, setDs] = useState(null);
  const [passwordRequests, setPasswordRequests] = useState([]);
  const [requestError, setRequestError] = useState('');
  const [error, setError] = useState('');
  const [loc, setLoc] = useState({ q: '', vai_tro: '', trang_thai: '' });
  const [dangXuLy, setDangXuLy] = useState(null); // ma_tk đang xử lý
  const emailCuaToi = (localStorage.getItem('userEmail') || '').toLowerCase();

  const loadPasswordRequests = () => {
    setRequestError('');
    return listPasswordRequests()
      .then(setPasswordRequests)
      .catch((err) => setRequestError(err.message));
  };

  useEffect(() => {
    loadPasswordRequests();
  }, []);

  useEffect(() => {
    const hen = setTimeout(() => {
      setError('');
      listUsers(loc).then(setDs).catch((err) => setError(err.message));
    }, 400);
    return () => clearTimeout(hen);
  }, [loc]);

  const doiLoc = (truong) => (e) => setLoc((l) => ({ ...l, [truong]: e.target.value }));

  // Đổi vai trò / trạng thái rồi thay dòng đó bằng dữ liệu backend trả về
  const capNhat = async (tk, thayDoi, hopThoai) => {
    if (!(await confirmDialog(hopThoai))) return;
    setDangXuLy(tk.ma_tk);
    try {
      const moi = await updateUser(tk.ma_tk, thayDoi);
      setDs((cu) => cu.map((x) => (x.ma_tk === moi.ma_tk ? moi : x)));
    } catch (err) {
      notify.error(err.message); // vd: "Không thể tự đổi vai trò hoặc khoá chính mình."
    } finally {
      setDangXuLy(null);
    }
  };

  const handleRole = (tk) => {
    const lenAdmin = tk.vai_tro !== 'QUAN_TRI';
    capNhat(
      tk,
      { vai_tro: lenAdmin ? 'QUAN_TRI' : 'KHACH_HANG' },
      {
        title: lenAdmin ? 'Nâng quyền?' : 'Hạ quyền?',
        message: `${lenAdmin ? 'Nâng' : 'Hạ'} quyền ${tk.email} thành ${lenAdmin ? 'Quản trị viên' : 'Khách hàng'}?`,
        confirmText: lenAdmin ? 'Nâng quyền' : 'Hạ quyền',
      }
    );
  };

  const handleLock = (tk) => {
    const khoa = tk.trang_thai === 'HOAT_DONG';
    capNhat(
      tk,
      { trang_thai: khoa ? 'BI_KHOA' : 'HOAT_DONG' },
      {
        title: khoa ? 'Khoá tài khoản?' : 'Mở khoá tài khoản?',
        message: khoa
          ? `Khoá ${tk.email}? Người này sẽ bị đăng xuất và không đăng nhập được nữa.`
          : `Mở khoá ${tk.email}?`,
        confirmText: khoa ? 'Khoá' : 'Mở khoá',
        danger: khoa,
      }
    );
  };

  const handleReset = async (tk, requestId = null) => {
    const chosenPassword = await promptDialog({
      title: `Cấp mật khẩu tạm cho ${tk.email}`,
      message: 'Mật khẩu mới (để trống = tạo ngẫu nhiên). Mật khẩu cũ sẽ không dùng được nữa.',
      placeholder: 'Để trống để tạo ngẫu nhiên',
      confirmText: 'Cấp mật khẩu',
    });
    if (chosenPassword === null) return;
    setDangXuLy(tk.ma_tk);
    try {
      const payload = chosenPassword ? { mat_khau_moi: chosenPassword } : {};
      const { mat_khau_tam: mk } = await resetUserPassword(tk.ma_tk, payload);
      notify.success('Đã cấp – nhớ gọi cho khách');
      await promptDialog({
        title: `Mật khẩu tạm của ${tk.email}`,
        message: 'Đã cấp – nhớ gọi cho khách. Mật khẩu này chỉ hiện một lần:',
        defaultValue: mk,
      });
      if (requestId) await loadPasswordRequests();
    } catch (err) {
      notify.error(err.message);
    } finally {
      setDangXuLy(null);
    }
  };

  const handleRejectRequest = async (row) => {
    const ghiChu = await promptDialog({
      title: 'Từ chối yêu cầu',
      message: `Từ chối yêu cầu của ${row.email}? Có thể nhập ghi chú cho quản trị viên:`,
      placeholder: 'Ghi chú (không bắt buộc)',
    });
    if (ghiChu === null) return;
    setDangXuLy(`request-${row.ma_yeu_cau}`);
    try {
      await rejectPasswordRequest(row.ma_yeu_cau, ghiChu);
      await loadPasswordRequests();
    } catch (err) {
      notify.error(err.message);
    } finally {
      setDangXuLy(null);
    }
  };

  return (
    <div className="admin-layout">
      <Sidebar />
      <main className="admin-main">
        <div className="permission-header-row">
          <h2 className="admin-page-title">Quản lý Tài khoản</h2>
        </div>

        <section className="password-requests-section">
          <h3>Yêu cầu cấp lại MK ({passwordRequests.length})</h3>
          {requestError && <p className="password-request-error">{requestError}</p>}
          <div className="permission-table-wrapper">
            <table className="permission-table password-requests-table">
              <thead>
                <tr>
                  <th>Thời gian</th><th>Email</th><th>Họ tên</th><th>SĐT</th>
                  <th>Lý do</th><th>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {passwordRequests.length === 0 && (
                  <tr><td colSpan={6} className="password-request-empty">
                    Không có yêu cầu đang chờ.
                  </td></tr>
                )}
                {passwordRequests.map((row) => (
                  <tr key={row.ma_yeu_cau}>
                    <td>{new Date(row.ngay_tao).toLocaleString('vi-VN')}</td>
                    <td>{row.email}</td>
                    <td>
                      {row.ho_ten}
                      {row.co_tai_khoan ? (
                        <small>
                          {row.khop_ho_ten ? '✅' : '❌'} vs {row.ho_ten_tai_khoan}
                          {' · '}#{row.ma_tk} · {row.trang_thai_tai_khoan}
                        </small>
                      ) : <small>❌ Không có tài khoản khớp</small>}
                    </td>
                    <td>
                      {row.so_dien_thoai} {row.co_tai_khoan && (
                        <small>{row.khop_sdt ? '✅' : '❌'} vs {row.so_dien_thoai_tai_khoan || '—'}</small>
                      )}
                    </td>
                    <td>{row.ly_do}</td>
                    <td className="permission-actions">
                      <button
                        className="btn-perm btn-password"
                        disabled={!row.ma_tk || dangXuLy !== null}
                        onClick={() => handleReset(
                          { ma_tk: row.ma_tk, email: row.email }, row.ma_yeu_cau
                        )}
                      >
                        Cấp MK tạm
                      </button>
                      <button
                        className="btn-perm btn-lock"
                        disabled={dangXuLy !== null}
                        onClick={() => handleRejectRequest(row)}
                      >
                        Từ chối
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* Tìm kiếm + lọc */}
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginBottom: 16, alignItems: 'center' }}>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <FiSearch />
            <input
              type="text"
              placeholder="Tìm email, họ tên, SĐT"
              value={loc.q}
              onChange={doiLoc('q')}
              style={{ padding: 8, minWidth: 240 }}
            />
          </span>
          <select value={loc.vai_tro} onChange={doiLoc('vai_tro')} style={{ padding: 8 }}>
            <option value="">Tất cả vai trò</option>
            <option value="QUAN_TRI">Quản trị viên</option>
            <option value="KHACH_HANG">Khách hàng</option>
          </select>
          <select value={loc.trang_thai} onChange={doiLoc('trang_thai')} style={{ padding: 8 }}>
            <option value="">Tất cả trạng thái</option>
            <option value="HOAT_DONG">Hoạt động</option>
            <option value="BI_KHOA">Bị khoá</option>
          </select>
        </div>

        {error && <p style={{ color: '#e53935' }}>{error}</p>}

        <div className="permission-table-wrapper">
          <table className="permission-table">
            <thead>
              <tr>
                <th>Email</th>
                <th>Họ tên</th>
                <th>Số đơn</th>
                <th>Vai trò</th>
                <th>Trạng thái</th>
                <th>Phân quyền</th>
              </tr>
            </thead>
            <tbody>
              {ds === null && !error && (
                <tr><td colSpan={6} style={{ textAlign: 'center' }}>Đang tải...</td></tr>
              )}
              {ds?.length === 0 && (
                <tr><td colSpan={6} style={{ textAlign: 'center' }}>Không có tài khoản nào.</td></tr>
              )}
              {ds?.map((tk) => {
                const laAdmin = tk.vai_tro === 'QUAN_TRI';
                const hoatDong = tk.trang_thai === 'HOAT_DONG';
                const laToi = tk.email.toLowerCase() === emailCuaToi;
                const ban = dangXuLy === tk.ma_tk;
                return (
                  <tr key={tk.ma_tk}>
                    <td className="user-email">
                      {tk.email} {laToi && <small style={{ color: '#888' }}>(bạn)</small>}
                    </td>
                    <td>{tk.ho_ten}</td>
                    <td>{tk.so_don}</td>
                    <td>
                      <span className={`role-badge ${laAdmin ? 'role-admin' : 'role-user'}`}>
                        {laAdmin ? <><FaCrown size={12} /> Admin</> : <><FaUser size={12} /> Khách</>}
                      </span>
                    </td>
                    <td>
                      <span className={`status-badge ${hoatDong ? 'status-active' : 'status-locked'}`}>
                        {hoatDong
                          ? <><span className="status-dot active-dot"></span> Hoạt động</>
                          : <><FaLock size={11} /> Bị khoá</>}
                      </span>
                    </td>
                    <td className="permission-actions">
                      {laToi ? (
                        <small style={{ color: '#888' }}>Không tự sửa tài khoản của mình</small>
                      ) : (
                        <>
                          <button
                            className={`btn-perm ${laAdmin ? 'btn-demote' : 'btn-promote'}`}
                            onClick={() => handleRole(tk)}
                            disabled={ban}
                          >
                            {laAdmin ? 'Hạ quyền ↓' : 'Nâng quyền ↑'}
                          </button>
                          <button className="btn-perm btn-lock" onClick={() => handleLock(tk)} disabled={ban}>
                            {hoatDong ? 'Khoá 🔒' : 'Mở khoá 🔓'}
                          </button>
                          <button className="btn-perm btn-password" onClick={() => handleReset(tk)} disabled={ban}>
                            Cấp MK tạm 🔑
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </main>
    </div>
  );
};

export default PermissionPage;
