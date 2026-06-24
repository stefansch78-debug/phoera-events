from django.contrib import admin
from .models import Event, TicketType, Order, Ticket, EquipmentItem, StaffEventAssignment


class TicketTypeInline(admin.TabularInline):
    model = TicketType
    extra = 1


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("name", "date", "venue", "is_published", "total_sold")
    list_filter = ("is_published",)
    search_fields = ("name", "venue")
    inlines = [TicketTypeInline]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("short_id", "customer_name", "customer_email", "event", "quantity", "total_amount", "payment_status")
    list_filter = ("payment_status", "event")
    search_fields = ("customer_name", "customer_email")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("id", "customer_name", "event", "checked_in", "checked_in_at")
    list_filter = ("checked_in", "event")
    search_fields = ("customer_name", "customer_email")


admin.site.register(EquipmentItem)
admin.site.register(StaffEventAssignment)
