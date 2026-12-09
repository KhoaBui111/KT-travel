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

// Trích xuất nguyên văn thông báo lỗi từ backend (hỗ trợ cả object, nested list của DRF many=True, và string)
function extractErrorMessage(data) {
  if (!data) return 'Có lỗi xảy ra, vui lòng thử lại.';
  if (typeof data === 'string') return data;
  if (Array.isArray(data)) {
    const lines = data
      .map((item, idx) => {
        const msg = extractErrorMessage(item);
        return msg && msg !== 'Có lỗi xảy ra, vui lòng thử lại.'
          ? `Dòng ${idx + 1}: ${msg}`
          : null;
      })
      .filter(Boolean);
    return lines.length ? lines.join('\n') : 'Có lỗi xảy ra, vui lòng thử lại.';
  }
  if (typeof data === 'object') {
    if (data.detail) return String(data.detail);
    const parts = [];
    for (const [key, val] of Object.entries(data)) {
      if (Array.isArray(val)) {
        const sub = val
          .map((v) => (typeof v === 'string' ? v : extractErrorMessage(v)))
          .filter(Boolean)
          .join(', ');
        if (sub) parts.push(key === 'non_field_errors' ? sub : `${key}: ${sub}`);
      } else if (val && typeof val === 'object') {
        const sub = extractErrorMessage(val);
        if (sub) parts.push(`${key}: ${sub}`);
      } else if (typeof val === 'string' && val) {
        parts.push(key === 'non_field_errors' ? val : `${key}: ${val}`);
      }
    }
    if (parts.length) return parts.join('\n');
  }
  return gopLoi(data);
}

async function requestRaw(path, { method = 'GET', body } = {}) {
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
  if (!res.ok) throw new Error(extractErrorMessage(data));
  return data;
}

/** Danh sách nhân viên (GET /api/staff/) */
export const getStaffList = async (includePast = false) =>
  toList(await request(includePast ? '/staff/?all=1' : '/staff/'));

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

/** Danh sách khách sạn từng đêm của 1 lịch khởi hành (GET /api/tours/departures/<ma_lkh>/hotels/) */
export const getDepartureHotels = async (maLkh) =>
  toList(await requestRaw(`/tours/departures/${maLkh}/hotels/`));

/** Lưu toàn bộ danh sách khách sạn của 1 lịch khởi hành (PUT /api/tours/departures/<ma_lkh>/hotels/) */
export const saveDepartureHotels = (maLkh, hotels) =>
  requestRaw(`/tours/departures/${maLkh}/hotels/`, {
    method: 'PUT',
    body: hotels,
  });
