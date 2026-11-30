from django.contrib import admin

from .models import LichKhoiHanh, Tour


class LichKhoiHanhInline(admin.TabularInline):
    model = LichKhoiHanh
    extra = 0


@admin.register(Tour)
class TourAdmin(admin.ModelAdmin):
    list_display = ("ma_tour", "ten_tour", "gia_co_ban", "so_ngay", "diem_khoi_hanh", "trang_thai")
    search_fields = ("ten_tour", "diem_den")
    inlines = [LichKhoiHanhInline]
