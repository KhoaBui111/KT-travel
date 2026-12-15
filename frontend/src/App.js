import React, { useEffect } from 'react';
import { Routes, Route, useLocation } from 'react-router-dom';
import './App.css';

// Auth Pages
import LoginPage from './components/auth/LoginPage';
import RegisterPage from './components/auth/RegisterPage';

// Public Pages
import HomePage from './components/public/HomePage';
import SearchPage from './components/public/SearchPage';
import TourDetailPage from './components/public/TourDetailPage';
import TransactionHistoryPage from './components/public/TransactionHistoryPage';
import TransactionDetailPage from './components/public/TransactionDetailPage';
import ForgotPasswordPage from './components/auth/ForgotPasswordPage';
import ResetPasswordPage from './components/auth/ResetPasswordPage';
import FavoritesPage from './components/public/FavoritesPage';

// Booking Pages
import CustomerInfoPage from './components/booking/CustomerInfoPage';
import ConfirmTourPage from './components/booking/ConfirmTourPage';
import PaymentPage from './components/booking/PaymentPage';
import CompletionPage from './components/booking/CompletionPage';
import VnpayReturnPage from './components/booking/VnpayReturnPage';

// Admin Pages
import DashboardPage from './components/admin/DashboardPage';
import TourManagementPage from './components/admin/TourManagementPage';
import AddTourPage from './components/admin/AddTourPage';
import CustomerTourPage from './components/admin/CustomerTourPage';
import PermissionPage from './components/admin/PermissionPage';
import CustomerDetailPage from './components/admin/CustomerDetailPage';
import StaffPage from './components/admin/StaffPage';
import CouponsPage from './components/admin/CouponsPage';

// Route Guard & Common
import AdminProtectedRoute from './components/common/AdminProtectedRoute';
import MessengerChat from './components/common/MessengerChat';
import Footer from './components/common/Footer';
import InfoPage from './components/public/InfoPage';
import FeedbackHost from './components/common/FeedbackHost';
import { getMe } from './services/authService';

function App() {
  const location = useLocation();
  const hideFooter = location.pathname.startsWith('/admin') || location.pathname === '/login' || location.pathname === '/register';

  // Mở web khi đang đăng nhập -> hỏi lại máy chủ 1 lần. Token hết hạn hoặc tài khoản đã bị
  // khoá thì API trả 401 -> session.js tự đăng xuất và đưa về trang Đăng nhập kèm lý do.
  useEffect(() => {
    if (localStorage.getItem('isLoggedIn') === 'true') getMe().catch(() => {});
  }, []);

  return (
    <div className="App">
      <FeedbackHost />
      <Routes>
        {/* ======= Auth Routes ======= */}
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />

        {/* ======= Public Routes ======= */}
        <Route path="/" element={<HomePage />} />
        <Route path="/search" element={<SearchPage />} />
        <Route path="/thong-tin/:slug" element={<InfoPage />} />
        <Route path="/tour/:id" element={<TourDetailPage />} />
        <Route path="/history" element={<TransactionHistoryPage />} />
        <Route path="/transaction/:id" element={<TransactionDetailPage />} />
        <Route path="/quen-mat-khau" element={<ForgotPasswordPage />} />
        <Route path="/dat-lai-mat-khau" element={<ResetPasswordPage />} />
        <Route path="/yeu-thich" element={<FavoritesPage />} />

        {/* ======= Booking Routes ======= */}
        <Route path="/booking/customer-info" element={<CustomerInfoPage />} />
        <Route path="/booking/confirm" element={<ConfirmTourPage />} />
        <Route path="/booking/payment" element={<PaymentPage />} />
        <Route path="/booking/complete" element={<CompletionPage />} />
        <Route path="/payment/vnpay-return" element={<VnpayReturnPage />} />

        {/* ======= Admin Routes (Được bảo vệ bởi AdminProtectedRoute) ======= */}
        <Route 
          path="/admin/dashboard" 
          element={
            <AdminProtectedRoute>
              <DashboardPage />
            </AdminProtectedRoute>
          } 
        />
        <Route 
          path="/admin/tours" 
          element={
            <AdminProtectedRoute>
              <TourManagementPage />
            </AdminProtectedRoute>
          } 
        />
        <Route 
          path="/admin/tours/add" 
          element={
            <AdminProtectedRoute>
              <AddTourPage />
            </AdminProtectedRoute>
          } 
        />
        <Route 
          path="/admin/tours/edit/:id" 
          element={
            <AdminProtectedRoute>
              <AddTourPage isEdit={true} />
            </AdminProtectedRoute>
          } 
        />
        <Route 
          path="/admin/customer-tours" 
          element={
            <AdminProtectedRoute>
              <CustomerTourPage />
            </AdminProtectedRoute>
          } 
        />
        <Route 
          path="/admin/permissions" 
          element={
            <AdminProtectedRoute>
              <PermissionPage />
            </AdminProtectedRoute>
          } 
        />
        <Route 
          path="/admin/customer/:id" 
          element={
            <AdminProtectedRoute>
              <CustomerDetailPage />
            </AdminProtectedRoute>
          } 
        />
        <Route 
          path="/admin/staff" 
          element={
            <AdminProtectedRoute>
              <StaffPage />
            </AdminProtectedRoute>
          } 
        />
        <Route
          path="/admin/coupons"
          element={<AdminProtectedRoute><CouponsPage /></AdminProtectedRoute>}
        />
      </Routes>

      {/* Footer chung cho toàn bộ website (loại trừ Admin và Auth) */}
      {!hideFooter && <Footer />}

      {/* Floating Messenger Chat */}
      <MessengerChat />
    </div>
  );
}

export default App;
