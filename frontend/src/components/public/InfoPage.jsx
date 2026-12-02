import React from 'react';
import { Link, NavLink, useParams, Navigate } from 'react-router-dom';
import Header from '../common/Header';
import './InfoPage.css';

/**
 * InfoPage - các trang thông tin tĩnh: /thong-tin/lien-he | chinh-sach-bao-mat | dieu-khoan-su-dung
 * Nội dung viết đúng với cách hệ thống đang hoạt động (giữ chỗ, phí huỷ, dữ liệu thu thập).
 */
const LIEN_HE = {
  tieuDe: 'Liên hệ hỗ trợ',
  noiDung: (
    <>
      <p>KT Travel hỗ trợ khách hàng 24/7 qua các kênh sau:</p>
      <ul>
        <li><strong>Hotline:</strong> 0901 234 567</li>
        <li><strong>Email:</strong> info@kttravel.com</li>
        <li><strong>Facebook Messenger:</strong> bấm biểu tượng Messenger ở góc phải màn hình</li>
        <li><strong>Văn phòng:</strong> TP. Hồ Chí Minh, Việt Nam — 8:00–17:30, Thứ 2 đến Thứ 7 (thanh toán tại quầy)</li>
      </ul>
      <h2>Câu hỏi thường gặp</h2>
      <h3>Tôi quên mật khẩu thì làm sao?</h3>
      <p>
        Liên hệ hotline hoặc email bằng chính địa chỉ email đã đăng ký. Quản trị viên sẽ cấp cho bạn một
        mật khẩu tạm; sau khi đăng nhập, vào <em>Đổi mật khẩu</em> để đặt lại mật khẩu mới. Nếu bạn
        đăng ký bằng Google, hãy dùng nút <em>Đăng nhập với Google</em>.
      </p>
      <h3>Tra cứu đơn đã đặt ở đâu?</h3>
      <p>
        Đăng nhập rồi mở <Link to="/history">Lịch sử đặt tour</Link>. Mỗi đơn có mã dạng <strong>#123</strong>,
        hãy cung cấp mã này khi liên hệ để được hỗ trợ nhanh hơn.
      </p>
    </>
  ),
};

const BAO_MAT = {
  tieuDe: 'Chính sách bảo mật',
  noiDung: (
    <>
      <p>
        Chính sách này mô tả dữ liệu KT Travel thu thập khi bạn sử dụng website, mục đích sử dụng và
        quyền của bạn đối với dữ liệu đó.
      </p>
      <h2>1. Dữ liệu chúng tôi thu thập</h2>
      <ul>
        <li><strong>Tài khoản:</strong> họ tên, email, số điện thoại, mật khẩu (được mã hoá một chiều, không ai đọc được).</li>
        <li><strong>Đăng nhập bằng Google:</strong> chỉ nhận email đã xác minh và họ tên từ Google. KT Travel không nhận mật khẩu Google của bạn.</li>
        <li><strong>Đơn đặt tour:</strong> thông tin người liên hệ và họ tên, ngày sinh, giới tính của từng hành khách (ngày sinh dùng để tính giá theo độ tuổi).</li>
        <li><strong>Thanh toán:</strong> mã giao dịch và kết quả do VNPay trả về. KT Travel <strong>không lưu</strong> số thẻ hay thông tin ngân hàng — bạn nhập các thông tin này trực tiếp trên trang của VNPay.</li>
      </ul>
      <h2>2. Mục đích sử dụng</h2>
      <ul>
        <li>Giữ chỗ, xác nhận đơn, hỗ trợ và hoàn tiền khi huỷ tour.</li>
        <li>Thống kê doanh thu nội bộ. Dữ liệu không được bán hay chia sẻ cho bên thứ ba ngoài mục đích thanh toán (VNPay).</li>
      </ul>
      <h2>3. Lưu trữ và bảo vệ</h2>
      <p>
        Dữ liệu lưu trên cơ sở dữ liệu của hệ thống, chỉ quản trị viên KT Travel truy cập được. Kết nối
        giữa trình duyệt và máy chủ được mã hoá (HTTPS).
      </p>
      <h2>4. Quyền của bạn</h2>
      <ul>
        <li>Xem lại thông tin đơn đặt tour trong <Link to="/history">Lịch sử đặt tour</Link>.</li>
        <li>Đổi mật khẩu bất cứ lúc nào.</li>
        <li>
          <strong>Huỷ tài khoản</strong> (menu tài khoản → Huỷ tài khoản): nếu chưa có đơn nào, tài khoản
          bị xoá hẳn; nếu đã có đơn, thông tin cá nhân của tài khoản được ẩn danh và chỉ giữ lại chứng từ
          giao dịch theo quy định kế toán.
        </li>
      </ul>
      <h2>5. Liên hệ</h2>
      <p>Mọi thắc mắc về dữ liệu cá nhân, vui lòng gửi về <strong>info@kttravel.com</strong>.</p>
    </>
  ),
};

const DIEU_KHOAN = {
  tieuDe: 'Điều khoản sử dụng',
  noiDung: (
    <>
      <h2>1. Đặt tour và giữ chỗ</h2>
      <p>Sau khi đặt, chỗ của bạn được giữ trong thời hạn tuỳ phương thức thanh toán:</p>
      <table className="info-table">
        <thead><tr><th>Phương thức</th><th>Thời hạn giữ chỗ</th></tr></thead>
        <tbody>
          <tr><td>VNPay</td><td>30 phút</td></tr>
          <tr><td>Chuyển khoản ngân hàng</td><td>24 giờ</td></tr>
          <tr><td>Thanh toán tại văn phòng</td><td>48 giờ</td></tr>
        </tbody>
      </table>
      <p>Quá hạn mà chưa thanh toán, đơn tự động huỷ và chỗ được trả lại cho khách khác.</p>

      <h2>2. Giá theo độ tuổi</h2>
      <p>
        Độ tuổi tính tại <strong>ngày khởi hành</strong>: người lớn từ 12 tuổi (100% giá), trẻ em 2–11 tuổi,
        em bé dưới 2 tuổi (miễn phí, không chiếm chỗ). Mỗi em bé phải đi kèm một người lớn.
      </p>

      <h2>3. Huỷ tour</h2>
      <p>Đơn <strong>chưa thanh toán</strong> được huỷ miễn phí. Đơn <strong>đã thanh toán</strong> chịu phí huỷ theo số ngày báo trước:</p>
      <table className="info-table">
        <thead><tr><th>Báo trước</th><th>Ngày thường</th><th>Lễ, Tết</th></tr></thead>
        <tbody>
          <tr><td>Từ 30 ngày</td><td>0%</td><td>20%</td></tr>
          <tr><td>15 – 29 ngày</td><td>0%</td><td>50%</td></tr>
          <tr><td>8 – 14 ngày</td><td>30%</td><td>100%</td></tr>
          <tr><td>3 – 7 ngày</td><td>50%</td><td>100%</td></tr>
          <tr><td>Dưới 3 ngày</td><td>100%</td><td>100%</td></tr>
        </tbody>
      </table>
      <p>Số tiền còn lại (tổng tiền − phí huỷ) được hoàn về cho khách. Tour đã khởi hành thì không huỷ được.</p>

      <h2>4. Trách nhiệm của khách hàng</h2>
      <ul>
        <li>Cung cấp đúng họ tên (như trên giấy tờ) và ngày sinh của hành khách.</li>
        <li>Mỗi tài khoản chỉ dùng cho một người; không đặt chỗ ảo để giữ chỗ.</li>
        <li>Chỉ đánh giá tour sau khi đã tham gia; nội dung đánh giá phải trung thực, không xúc phạm.</li>
      </ul>
      <p>Bằng việc đăng ký tài khoản, bạn đồng ý với các điều khoản trên và <Link to="/thong-tin/chinh-sach-bao-mat">Chính sách bảo mật</Link>.</p>
    </>
  ),
};

export const TRANG_THONG_TIN = {
  'lien-he': LIEN_HE,
  'chinh-sach-bao-mat': BAO_MAT,
  'dieu-khoan-su-dung': DIEU_KHOAN,
};

const InfoPage = () => {
  const { slug } = useParams();
  const trang = TRANG_THONG_TIN[slug];
  if (!trang) return <Navigate to="/thong-tin/lien-he" replace />;

  return (
    <div className="info-page">
      <Header />
      <div className="container info-layout">
        <nav className="info-nav">
          <NavLink to="/thong-tin/lien-he">Liên hệ hỗ trợ</NavLink>
          <NavLink to="/thong-tin/chinh-sach-bao-mat">Chính sách bảo mật</NavLink>
          <NavLink to="/thong-tin/dieu-khoan-su-dung">Điều khoản sử dụng</NavLink>
        </nav>
        <article className="info-content">
          <h1>{trang.tieuDe}</h1>
          {trang.noiDung}
        </article>
      </div>
    </div>
  );
};

export default InfoPage;
