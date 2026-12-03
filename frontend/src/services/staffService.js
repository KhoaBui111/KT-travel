/* ============================================
   STAFF SERVICE - Quản lý nhân viên & phân công lịch khởi hành (Admin)
   ============================================ */

import { gopLoi } from './authService';
import { xuLyLoiXacThuc } from './session';

const API_URL =
  process.env.REACT_APP_API_URL || 'https://kt-travel.onrender.com/api';

async function request(path, { method = 'GET', body } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  const token = localStorage.getItem('authToken');
  if (token) headers.Authorization = `Bearer ${token}`;

  let res;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error('Không kết nối được máy chủ. Vui lòng thử lại.');
  }

  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  xuLyLoiXacThuc(res.status, data, Boolean(headers.Authorization));
  if (!res.ok) throw new Error(gopLoi(data));
  return data;
}

const toList = (data) => (Array.isArray(data) ? data : data?.results || []);

/** Danh sách nhân viên (GET /api/staff/) */
export const getStaffList = async () => toList(await request('/staff/'));

/** Thêm nhân viên mới (POST /api/staff/) */
export const createStaff = ({ ten_nv, so_dien_thoai }) =>
  request('/staff/', {
    method: 'POST',
    body: { ten_nv: ten_nv.trim(), so_dien_thoai: so_dien_thoai.trim() },
  });

/** Cập nhật nhân viên / đánh dấu nghỉ việc (PATCH /api/staff/<id>/) */
export const updateStaff = (id, payload) =>
  request(`/staff/${id}/`, { method: 'PATCH', body: payload });

/** Danh sách nhân viên đã phân công cho 1 lịch khởi hành */
export const getDepartureStaff = async (maLkh) =>
  toList(await request(`/tours/departures/${maLkh}/staff/`));

/** Phân công nhân viên + vai trò cho 1 lịch khởi hành */
export const assignDepartureStaff = (maLkh, { ma_nv, vai_tro }) =>
  request(`/tours/departures/${maLkh}/staff/`, {
    method: 'POST',
    body: { ma_nv: Number(ma_nv), vai_tro },
  });

/** Gỡ phân công nhân viên khỏi lịch khởi hành */
export const removeDepartureStaff = (maLkh, maPhanCong) =>
  request(`/tours/departures/${maLkh}/staff/${maPhanCong}/`, {
    method: 'DELETE',
  });
