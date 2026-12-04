"""Tạo và kiểm tra token đăng nhập.

Token = mã tài khoản + thời điểm tạo, được KÝ bằng DJANGO_SECRET_KEY.
- Không cần bảng lưu token (stateless).
- Ai sửa token thì chữ ký sai -> bị từ chối.
- Token hết hạn sau TOKEN_HET_HAN giây.
"""

from django.contrib.auth.hashers import is_password_usable
from django.core import signing

SALT = "kt-travel.dang-nhap"
TOKEN_HET_HAN = 60 * 60 * 24 * 7  # 7 ngày


def dau_van_tay_mat_khau(mat_khau_bam):
    if not mat_khau_bam or not is_password_usable(mat_khau_bam):
        return "no-password"
    return mat_khau_bam[-10:]


def tao_token(tai_khoan):
    return signing.dumps(
        {
            "ma_tk": tai_khoan.ma_tk,
            "mat_khau_dau_van_tay": dau_van_tay_mat_khau(tai_khoan.mat_khau),
        },
        salt=SALT,
    )


def doc_token(token):
    """Trả về payload nếu token hợp lệ, ngược lại trả về None."""
    try:
        du_lieu = signing.loads(token, salt=SALT, max_age=TOKEN_HET_HAN)
    except signing.BadSignature:  # gồm cả SignatureExpired
        return None
    return du_lieu
