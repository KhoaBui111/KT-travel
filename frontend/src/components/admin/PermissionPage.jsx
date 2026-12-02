import React, { useEffect, useState } from 'react';
import { FaCrown, FaUser, FaLock } from 'react-icons/fa';
import { FiSearch } from 'react-icons/fi';
import Sidebar from '../common/Sidebar';
import { listUsers, updateUser, resetUserPassword, deleteUser } from '../../services/authService';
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
  const [error, setError] = useState('');
  const [loc, setLoc] = useState({ q: '', vai_tro: '', trang_thai: '' });
  const [dangXuLy, setDangXuLy] = useState(null); // ma_tk đang xử lý
  const emailCuaToi = (localStorage.getItem('userEmail') || '').toLowerCase();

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

  const handleReset = async (tk) => {
    const ok = await confirmDialog({
      title: 'Cấp mật khẩu tạm?',
      message: `Cấp mật khẩu tạm mới cho ${tk.email}? Mật khẩu cũ sẽ không dùng được nữa.`,
      confirmText: 'Cấp mật khẩu',
    });
    if (!ok) return;
    setDangXuLy(tk.ma_tk);
    try {
      const { mat_khau_tam: mk } = await resetUserPassword(tk.ma_tk);
      // Chỉ hiện 1 lần, không lưu ở đâu cả. Admin báo riêng cho khách rồi khách tự đổi mật khẩu.
      await promptDialog({
        title: `Mật khẩu tạm của ${tk.email}`,
        message: 'Chỉ hiện 1 lần, hãy sao chép và báo riêng cho khách:',
        defaultValue: mk,
      });
    } catch (err) {
      notify.error(err.message);
    } finally {
      setDangXuLy(null);
    }
  };

  // Xoá vĩnh viễn: phải gõ lại email (tránh bấm nhầm). Khách đã có đơn -> backend từ chối, gợi ý Khoá
  const handleDelete = async (tk) => {
    const xacNhan = await promptDialog({
      title: `XOÁ VĨNH VIỄN tài khoản ${tk.email}?`,
      message: 'Thao tác này KHÔNG THỂ hoàn tác.\n\nGõ lại đúng email của tài khoản để xác nhận:',
      placeholder: tk.email,
      confirmText: 'Xoá vĩnh viễn',
      danger: true,
    });
    if (xacNhan === null) return; // bấm Huỷ
    setDangXuLy(tk.ma_tk);
    try {
      const { detail } = await deleteUser(tk.ma_tk, xacNhan);
      setDs((cu) => cu.filter((x) => x.ma_tk !== tk.ma_tk));
      notify.success(detail);
    } catch (err) {
      notify.error(err.message); // vd: "Tài khoản có 2 đơn đặt tour nên không thể xoá vĩnh viễn..."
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
                          {!laAdmin && (
                            <button
                              className="btn-perm btn-demote"
                              onClick={() => handleDelete(tk)}
                              disabled={ban || tk.so_don > 0}
                              title={tk.so_don > 0
                                ? `Có ${tk.so_don} đơn đặt tour: không xoá được (giữ lịch sử giao dịch), hãy dùng Khoá`
                                : 'Xoá vĩnh viễn tài khoản này'}
                              style={tk.so_don > 0 ? { opacity: 0.4, cursor: 'not-allowed' } : undefined}
                            >
                              Xoá 🗑
                            </button>
                          )}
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
