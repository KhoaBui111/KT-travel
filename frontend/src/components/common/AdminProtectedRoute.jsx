import React, { useEffect } from 'react';
import { Navigate } from 'react-router-dom';
import { notify } from './feedback';

/**
 * AdminProtectedRoute - Bảo vệ các route Quản trị viên
 * Kiểm tra trạng thái đăng nhập và role admin từ localStorage.
 * Nếu chưa đăng nhập hoặc không phải admin, thông báo và redirect về /login với replace: true
 */
const AdminProtectedRoute = ({ children }) => {
  const isLoggedIn = localStorage.getItem('isLoggedIn') === 'true';
  const userRole = localStorage.getItem('userRole');
  const allowed = isLoggedIn && userRole === 'admin';

  useEffect(() => {
    if (!allowed) {
      notify.error('⚠️ Quyền truy cập bị từ chối! Bạn chưa đăng nhập hoặc không có quyền Quản trị viên.');
    }
  }, [allowed]);

  if (!allowed) {
    return <Navigate to="/login" replace />;
  }

  return children;
};

export default AdminProtectedRoute;
