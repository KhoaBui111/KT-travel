/* ============================================
   FEEDBACK - thay alert / confirm / prompt của trình duyệt
   bằng thông báo và hộp thoại ngay trên trang (FeedbackHost vẽ ra).

   Cách dùng ở bất kỳ component nào:
     import { notify, confirmDialog, promptDialog } from '../common/feedback';

     notify.success('Đã lưu tour');          // thông báo nhỏ góc phải, tự tắt
     notify.error(err.message);               // lỗi (đỏ)
     notify.info('Đơn vẫn được giữ chỗ');     // thông tin (xanh)

     if (!(await confirmDialog({ title: 'Xoá tour?', message: 'Không hoàn tác được.', danger: true }))) return;

     const lyDo = await promptDialog({ title: 'Lý do huỷ', placeholder: 'Không bắt buộc' });
     if (lyDo === null) return;               // bấm Huỷ -> null; bấm OK -> chuỗi (có thể rỗng)

   Vì sao không dùng alert(): Chrome có thể chặn hộp thoại, trông thô, và chặn cả trang.
   ============================================ */

let host = null; // FeedbackHost đăng ký vào đây khi được gắn vào App

export const _ganHost = (h) => {
  host = h;
};

const hien = (loai, noiDung, thoiGian) => {
  const msg = typeof noiDung === 'string' ? noiDung : String(noiDung ?? '');
  if (host) host.themToast({ loai, noiDung: msg, thoiGian });
  else window.alert(msg); // dự phòng: chưa gắn FeedbackHost (vd. trong test)
};

export const notify = {
  success: (msg, thoiGian = 3500) => hien('success', msg, thoiGian),
  error: (msg, thoiGian = 6000) => hien('error', msg, thoiGian),
  info: (msg, thoiGian = 4500) => hien('info', msg, thoiGian),
};

/**
 * Hộp xác nhận. Trả về Promise<boolean>.
 * @param {{title?: string, message?: string, confirmText?: string, cancelText?: string, danger?: boolean}} opts
 */
export const confirmDialog = (opts = {}) => {
  if (!host) return Promise.resolve(window.confirm([opts.title, opts.message].filter(Boolean).join('\n')));
  return new Promise((resolve) => host.moHopThoai({ kieu: 'confirm', ...opts, resolve }));
};

/**
 * Hộp nhập chữ. Trả về Promise<string | null> (null = bấm Huỷ).
 * @param {{title?: string, message?: string, placeholder?: string, defaultValue?: string,
 *          confirmText?: string, cancelText?: string, danger?: boolean, multiline?: boolean}} opts
 */
export const promptDialog = (opts = {}) => {
  if (!host) {
    return Promise.resolve(
      window.prompt([opts.title, opts.message].filter(Boolean).join('\n'), opts.defaultValue || '')
    );
  }
  return new Promise((resolve) => host.moHopThoai({ kieu: 'prompt', ...opts, resolve }));
};
