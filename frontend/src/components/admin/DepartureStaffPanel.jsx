import React, { useEffect, useState } from 'react';
import { FiUserPlus, FiX, FiPhone } from 'react-icons/fi';
import {
  getStaffList,
  getDepartureStaff,
  assignDepartureStaff,
  removeDepartureStaff,
} from '../../services/staffService';
import { VAI_TRO_NHAN_VIEN } from '../../utils/tripFormatters';
import { notify, confirmDialog } from '../common/feedback';
import './DepartureStaffPanel.css';

const ROLE_OPTIONS = [
  { value: 'HUONG_DAN_VIEN', label: 'Hướng dẫn viên' },
  { value: 'GIAM_SAT', label: 'Giám sát tour' },
  { value: 'DIEU_HANH', label: 'Trực điều hành' },
];

/**
 * DepartureStaffPanel - Phân công nhân viên cho 1 lịch khởi hành (maLkh)
 * Chọn nhân viên đang làm + vai trò (Hướng dẫn viên / Giám sát tour / Trực điều hành), gỡ phân công.
 */
const DepartureStaffPanel = ({ maLkh, staffList: externalStaff }) => {
  const [assignments, setAssignments] = useState([]);
  const [staffCatalog, setStaffCatalog] = useState(externalStaff || []);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [selectedStaff, setSelectedStaff] = useState('');
  const [selectedRole, setSelectedRole] = useState('HUONG_DAN_VIEN');

  useEffect(() => {
    if (externalStaff) setStaffCatalog(externalStaff);
  }, [externalStaff]);

  useEffect(() => {
    if (!maLkh) return;
    let active = true;
    setLoading(true);
    const tasks = [getDepartureStaff(maLkh)];
    if (!externalStaff) tasks.push(getStaffList());

    Promise.all(tasks)
      .then(([assigned, allStaff]) => {
        if (!active) return;
        setAssignments(assigned || []);
        if (allStaff) setStaffCatalog(allStaff);
      })
      .catch((err) => {
        if (active) notify.error(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [maLkh, externalStaff]);

  const activeStaff = staffCatalog.filter((nv) => nv.trang_thai !== 'NGHI_VIEC');
  const assignedStaffIds = new Set(
    assignments.map((pc) => Number(pc.ma_nv ?? pc.nhan_vien?.ma_nv ?? pc.nhan_vien))
  );

  const handleAssign = async () => {
    if (!selectedStaff) {
      notify.info('Vui lòng chọn nhân viên để phân công.');
      return;
    }
    setSaving(true);
    try {
      const created = await assignDepartureStaff(maLkh, {
        ma_nv: selectedStaff,
        vai_tro: selectedRole,
      });
      if (created && typeof created === 'object') {
        setAssignments((prev) => [...prev, created]);
      } else {
        setAssignments(await getDepartureStaff(maLkh));
      }
      setSelectedStaff('');
      notify.success('Đã phân công nhân viên.');
    } catch (err) {
      notify.error(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleRemove = async (pc) => {
    const maPhanCong = pc.ma_phan_cong ?? pc.id;
    const ten = pc.ten_nv || pc.ten || pc.nhan_vien?.ten_nv || 'nhân viên này';
    const ok = await confirmDialog({
      title: 'Gỡ phân công?',
      message: `Gỡ ${ten} khỏi lịch khởi hành này?`,
      confirmText: 'Gỡ phân công',
      danger: true,
    });
    if (!ok) return;

    setSaving(true);
    try {
      await removeDepartureStaff(maLkh, maPhanCong);
      setAssignments((prev) =>
        prev.filter((item) => (item.ma_phan_cong ?? item.id) !== maPhanCong)
      );
      notify.success('Đã gỡ phân công.');
    } catch (err) {
      notify.error(err.message);
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <p className="dep-staff-loading">Đang tải danh sách phân công...</p>;
  }

  return (
    <div className="dep-staff-panel">
      {/* Danh sách đã phân công */}
      {assignments.length === 0 ? (
        <p className="dep-staff-empty">Chưa có nhân viên nào được phân công cho chuyến này.</p>
      ) : (
        <div className="dep-staff-list">
          {assignments.map((pc, idx) => {
            const maPc = pc.ma_phan_cong ?? pc.id ?? idx;
            const ten = pc.ten_nv || pc.ten || pc.nhan_vien?.ten_nv || '—';
            const sdt = pc.so_dien_thoai || pc.nhan_vien?.so_dien_thoai;
            const roleLabel =
              pc.vai_tro_hien_thi || VAI_TRO_NHAN_VIEN[pc.vai_tro] || pc.vai_tro;

            return (
              <div key={maPc} className="dep-staff-chip">
                <div className="dep-staff-chip-info">
                  <span className="dep-staff-role">{roleLabel}</span>
                  <strong>{ten}</strong>
                  {sdt && (
                    <span className="dep-staff-phone">
                      <FiPhone size={12} /> {sdt}
                    </span>
                  )}
                </div>
                <button
                  type="button"
                  className="dep-staff-remove"
                  onClick={() => handleRemove(pc)}
                  disabled={saving}
                  title="Gỡ phân công"
                >
                  <FiX size={14} /> Gỡ
                </button>
              </div>
            );
          })}
        </div>
      )}

      {/* Form thêm phân công */}
      <div className="dep-staff-form">
        <select
          className="form-select"
          value={selectedStaff}
          onChange={(e) => setSelectedStaff(e.target.value)}
          disabled={saving || activeStaff.length === 0}
        >
          <option value="">
            {activeStaff.length === 0
              ? '-- Chưa có nhân viên đang làm --'
              : '-- Chọn nhân viên --'}
          </option>
          {activeStaff.map((nv) => {
            const id = nv.ma_nv ?? nv.id;
            const daCo = assignedStaffIds.has(Number(id));
            return (
              <option key={id} value={id} disabled={daCo}>
                {nv.ten_nv} ({nv.so_dien_thoai}){daCo ? ' — Đã phân công' : ''}
              </option>
            );
          })}
        </select>

        <select
          className="form-select"
          value={selectedRole}
          onChange={(e) => setSelectedRole(e.target.value)}
          disabled={saving}
        >
          {ROLE_OPTIONS.map((r) => (
            <option key={r.value} value={r.value}>
              {r.label}
            </option>
          ))}
        </select>

        <button
          type="button"
          className="btn-inline-add"
          onClick={handleAssign}
          disabled={saving || !selectedStaff}
        >
          <FiUserPlus size={15} /> Phân công
        </button>
      </div>
    </div>
  );
};

export default DepartureStaffPanel;
