from django.contrib import admin
from .models import Order, Ticket


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("order_id", "customer_phone", "customer_name", "status", "courier", "awb", "created_at", "total")
    list_filter = ("status", "courier")
    search_fields = ("order_id", "customer_phone", "awb", "customer_name")


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("ticket_id", "customer_phone", "channel", "status", "created_at")
    list_filter = ("status", "channel")
    search_fields = ("ticket_id", "customer_phone", "message")
