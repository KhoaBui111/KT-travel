import React, { useEffect, useState } from 'react';
import { FiPlus, FiEdit, FiSearch, FiUserX, FiUserCheck, FiX } from 'react-icons/fi';
import Sidebar from '../common/Sidebar';
import { getStaffList, createStaff, updateStaff } from '../../services/staffService';
import { notify, confirmDialog } from '../common/feedback';
import './StaffPage.css';

/**
 * StaffPage (/admin/staff)
 * Quản lý nhân viên: danh sách, thêm, sửa, đánh dấu nghỉ việc.
 * KHÔNG có nút xoá (nhân viên nghỉ việc chỉ đổi trang_thai = NGHI_VIEC).
 */
const StaffPage = () => {
  const [staff, setStaff] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [onlyAssigned, setOnlyAssigned] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [assignmentStaff, setAssignmentStaff] = useState(null);
  const [assignments, setAssignments] = useState([]);
  const [showPastAssignments, setShowPastAssignments] = useState(false);
  const [assignmentsLoading, setAssignmentsLoading] = useState(false);
  const [assignmentsError, setAssignmentsError] = useState('');

  // Modal thêm / sửa
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [tenNv, setTenNv] = useState('');
  const [soDienThoai, setSoDienThoai] = useState('');
  const [saving, setSaving] = useState(false);

  const loadStaff = () => {
    setLoading(true);
    setError('');
    getStaffList()
      .then(setStaff)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadStaff();
  }, []);

  const openAdd = () => {
    setEditing(null);
    setTenNv('');
    setSoDienThoai('');
    setModalOpen(true);
  };

  const openEdit = (nv) => {
    setEditing(nv);
    setTenNv(nv.ten_nv || '');
    setSoDienThoai(nv.so_dien_thoai || '');
    setModalOpen(true);
  };

  const closeModal = () => {
    if (saving) return;
    setModalOpen(false);
    setEditing(null);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    if (!tenNv.trim() || !soDienThoai.trim()) {
      notify.error('Vui lòng nhập đầy đủ tên nhân viên và số điện thoại.');
      return;
    }

    setSaving(true);
    try {
      if (editing) {
        const id = editing.ma_nv ?? editing.id;
        const updated = await updateStaff(id, {
          ten_nv: tenNv.trim(),
          so_dien_thoai: soDienThoai.trim(),
        });
        setStaff((prev) =>
          prev.map((item) => ((item.ma_nv ?? item.id) === id ? updated : item))
        );
        notify.success('Đã cập nhật thông tin nhân viên.');
      } else {
        const created = await createStaff({
          ten_nv: tenNv,
          so_dien_thoai: soDienThoai,
        });
        setStaff((prev) => [created, ...prev]);
        notify.success('Đã thêm nhân viên mới.');
      }
      setModalOpen(false);
    } catch (err) {
      notify.error(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleToggleStatus = async (nv) => {
    const id = nv.ma_nv ?? nv.id;
    const isWorking = nv.trang_thai !== 'NGHI_VIEC';
    const nextStatus = isWorking ? 'NGHI_VIEC' : 'DANG_LAM';

    const ok = await confirmDialog({
      title: isWorking ? 'Đánh dấu nghỉ việc?' : 'Khôi phục đang làm?',
      message: isWorking
        ? `Đánh dấu nhân viên "${nv.ten_nv}" đã nghỉ việc? Nhân viên nghỉ việc sẽ không thể phân công cho chuyến mới.`
        : `Đánh dấu nhân viên "${nv.ten_nv}" đang làm việc trở lại?`,
      confirmText: isWorking ? 'Nghỉ việc' : 'Đang làm',
      danger: isWorking,
    });
    if (!ok) return;

    setBusyId(id);
    try {
      const updated = await updateStaff(id, { trang_thai: nextStatus });
      setStaff((prev) =>
        prev.map((item) => ((item.ma_nv ?? item.id) === id ? updated : item))
      );
      notify.success(isWorking ? 'Đã đánh dấu nghỉ việc.' : 'Đã cập nhật trạng thái đang làm.');
    } catch (err) {
      notify.error(err.message);
    } finally {
      setBusyId(null);
    }
  };

  const filtered = staff.filter((nv) => {
    const q = search.trim().toLowerCase();
    const matchText =
      !q ||
      (nv.ten_nv || '').toLowerCase().includes(q) ||
      (nv.so_dien_thoai || '').toLowerCase().includes(q);
    const matchStatus = !statusFilter || nv.trang_thai === statusFilter;
    const matchAssigned = !onlyAssigned || (nv.so_chuyen_sap_toi || 0) > 0;
    return matchText && matchStatus && matchAssigned;
  });

  const openAssignments = (nv) => {
    setAssignmentStaff(nv);
    setAssignments(nv.phan_cong || []);
    setShowPastAssignments(false);
    setAssignmentsError('');
  };

  const togglePastAssignments = async (event) => {
    const includePast = event.target.checked;
    setShowPastAssignments(includePast);
    setAssignmentsError('');
    if (!includePast || !assignmentStaff) {
      setAssignments(assignmentStaff?.phan_cong || []);
      return;
    }

    setAssignmentsLoading(true);
    try {
      const rows = await getStaffList(true);
      const id = assignmentStaff.ma_nv ?? assignmentStaff.id;
      const refreshed = rows.find((item) => (item.ma_nv ?? item.id) === id);
      setAssignments(refreshed?.phan_cong || []);
    } catch (err) {
      setAssignmentsError(err.message || 'Không thể tải phân công.');
    } finally {
      setAssignmentsLoading(false);
    }
  };

  return (
    <div className="admin-layout">
      <Sidebar />
      <main className="admin-main">
        <div className="staff-header-row">
          <h1 className="page-title" style={{ margin: 0 }}>Quản lý Nhân viên</h1>
          <button type="button" className="btn-add-tour" onClick={openAdd}>
            <FiPlus size={16} /> Thêm nhân viên
          </button>
        </div>

        <div className="staff-toolbar">
          <div className="staff-search">
            <FiSearch className="search-icon" />
            <input
              type="text"
              placeholder="Tìm tên nhân viên hoặc SĐT..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="search-input"
            />
          </div>
          <select
            className="staff-filter"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">Tất cả trạng thái</option>
            <option value="DANG_LAM">Đang làm</option>
            <option value="NGHI_VIEC">Nghỉ việc</option>
          </select>
          <label className="staff-assigned-filter">
            <input type="checkbox" checked={onlyAssigned}
              onChange={(event) => setOnlyAssigned(event.target.checked)} />
            Chỉ nhân viên đang có chuyến
          </label>
        </div>

        {error && <p className="staff-error">{error}</p>}

        <div className="staff-table-wrapper">
          <table className="staff-table">
            <thead>
              <tr>
                <th>Mã NV</th>
                <th>Họ và tên</th>
                <th>Số điện thoại</th>
                <th>Trạng thái</th>
                <th>Chuyến được phân công</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {loading && (
                <tr>
                  <td colSpan={6} style={{ textAlign: 'center' }}>Đang tải danh sách nhân viên...</td>
                </tr>
              )}
              {!loading && filtered.length === 0 && (
                <tr>
                  <td colSpan={6} style={{ textAlign: 'center' }}>Chưa có nhân viên phù hợp.</td>
                </tr>
              )}
              {!loading &&
                filtered.map((nv) => {
                  const id = nv.ma_nv ?? nv.id;
                  const isWorking = nv.trang_thai !== 'NGHI_VIEC';
                  const isBusy = busyId === id;

                  return (
                    <tr key={id}>
                      <td>#{id}</td>
                      <td className="staff-name-cell">{nv.ten_nv}</td>
                      <td>{nv.so_dien_thoai}</td>
                      <td>
                        <span className={`staff-status ${isWorking ? 'working' : 'resigned'}`}>
                          {isWorking ? 'Đang làm' : 'Nghỉ việc'}
                        </span>
                      </td>
                      <td>
                        <button type="button" className="btn-staff-assignments"
                          onClick={() => openAssignments(nv)}>
                          <span className="staff-assignment-count">{nv.so_chuyen_sap_toi || 0}</span>
                          Xem phân công
                        </button>
                      </td>
                      <td className="staff-actions-cell">
                        <button
                          type="button"
                          className="btn-staff-edit"
                          onClick={() => openEdit(nv)}
                          disabled={isBusy}
                        >
                          <FiEdit size={14} /> Sửa
                        </button>
                        <button
                          type="button"
                          className={`btn-staff-status ${isWorking ? 'to-resign' : 'to-work'}`}
                          onClick={() => handleToggleStatus(nv)}
                          disabled={isBusy}
                        >
                          {isWorking ? <FiUserX size={14} /> : <FiUserCheck size={14} />}
                          {isWorking ? 'Đánh dấu nghỉ việc' : 'Cho làm lại'}
                        </button>
                      </td>
                    </tr>
                  );
                })}
            </tbody>
          </table>
        </div>

        {assignmentStaff && (
          <div className="staff-modal-overlay" onMouseDown={() => setAssignmentStaff(null)}>
            <div className="staff-assignments-modal" role="dialog" aria-modal="true"
              aria-labelledby="staff-assignments-title"
              onMouseDown={(event) => event.stopPropagation()}>
              <div className="staff-modal-head">
                <div>
                  <h2 id="staff-assignments-title">Phân công: {assignmentStaff.ten_nv}</h2>
                  <p>{assignmentStaff.so_chuyen_sap_toi || 0} chuyến sắp tới</p>
                </div>
                <button type="button" className="staff-modal-close"
                  onClick={() => setAssignmentStaff(null)} aria-label="Đóng">
                  <FiX size={18} />
                </button>
              </div>
              <label className="staff-past-toggle">
                <input type="checkbox" checked={showPastAssignments}
                  onChange={togglePastAssignments} />
                Hiện cả chuyến đã qua
              </label>
              {assignmentsError && <p className="staff-error" role="alert">{assignmentsError}</p>}
              <div className="staff-table-wrapper">
                <table className="staff-table staff-assignment-table">
                  <thead><tr><th>Tour</th><th>Ngày đi – về</th><th>Vai trò</th></tr></thead>
                  <tbody>
                    {assignmentsLoading && <tr><td colSpan={3}>Đang tải phân công...</td></tr>}
                    {!assignmentsLoading && assignments.length === 0 && (
                      <tr><td colSpan={3} className="staff-no-assignments">Chưa phân công</td></tr>
                    )}
                    {!assignmentsLoading && assignments.map((item) => (
                      <tr key={item.ma_phan_cong}>
                        <td>{item.ten_tour}</td>
                        <td>{new Date(item.ngay_khoi_hanh).toLocaleDateString('vi-VN')} – {' '}
                          {new Date(item.ngay_ket_thuc).toLocaleDateString('vi-VN')}</td>
                        <td>{item.vai_tro_hien_thi}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {modalOpen && (
          <div className="staff-modal-overlay" onMouseDown={closeModal}>
            <div
              className="staff-modal"
              role="dialog"
              aria-modal="true"
              onMouseDown={(e) => e.stopPropagation()}
            >
              <div className="staff-modal-head">
                <h2>{editing ? 'Chỉnh sửa nhân viên' : 'Thêm nhân viên mới'}</h2>
                <button type="button" className="staff-modal-close" onClick={closeModal}>
                  <FiX size={18} />
                </button>
              </div>

              <form onSubmit={handleSave} className="staff-modal-form">
                <div className="form-group">
                  <label className="form-label">Họ và tên</label>
                  <input
                    type="text"
                    className="form-input"
                    value={tenNv}
                    onChange={(e) => setTenNv(e.target.value)}
                    placeholder="VD: Nguyễn Văn An"
                    required
                    autoFocus
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Số điện thoại</label>
                  <input
                    type="tel"
                    className="form-input"
                    value={soDienThoai}
                    onChange={(e) => setSoDienThoai(e.target.value)}
                    placeholder="VD: 0909123456"
                    required
                  />
                </div>
                <div className="staff-modal-actions">
                  <button type="button" className="btn-modal-cancel" onClick={closeModal} disabled={saving}>
                    Huỷ
                  </button>
                  <button type="submit" className="btn-modal-save" disabled={saving}>
                    {saving ? 'Đang lưu...' : editing ? 'Lưu thay đổi' : 'Thêm nhân viên'}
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

export default StaffPage;
