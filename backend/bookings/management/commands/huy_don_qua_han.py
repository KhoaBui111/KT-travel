"""python manage.py huy_don_qua_han -> huỷ các đơn chưa thanh toán đã quá hạn giữ chỗ.

(API cũng tự gọi việc này mỗi khi xem tour / đặt tour, lệnh này dùng khi muốn chạy tay
hoặc đặt lịch chạy định kỳ.)
"""

from django.core.management.base import BaseCommand

from bookings.services import huy_don_qua_han


class Command(BaseCommand):
    help = "Huỷ các đơn CHO_THANH_TOAN đã quá hạn giữ chỗ và trả lại chỗ"

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(f"Đã huỷ {huy_don_qua_han()} đơn quá hạn."))
