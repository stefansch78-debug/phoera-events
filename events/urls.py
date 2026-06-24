from django.urls import path
from . import views

urlpatterns = [
    # Public
    path("", views.home, name="home"),
    path("events/<uuid:pk>/", views.event_detail, name="event_detail"),
    path("events/<uuid:pk>/order/", views.create_order, name="create_order"),
    path("confirmation/<uuid:pk>/", views.confirmation, name="confirmation"),
    path("payfast/notify/", views.payfast_notify, name="payfast_notify"),
    path("tickets/<uuid:pk>/verify/", views.ticket_verify, name="ticket_verify"),

    # Staff portal
    path("staff/", views.staff_dashboard, name="staff_dashboard"),
    path("staff/events/<uuid:event_pk>/attendees/", views.staff_attendees, name="staff_attendees"),
    path("staff/events/<uuid:event_pk>/attendees/<uuid:ticket_pk>/toggle/", views.staff_checkin_toggle, name="staff_checkin_toggle"),
    path("staff/events/<uuid:event_pk>/equipment/", views.staff_equipment, name="staff_equipment"),
    path("staff/events/<uuid:event_pk>/equipment/<uuid:item_pk>/toggle/", views.staff_equipment_toggle, name="staff_equipment_toggle"),
    path("staff/events/<uuid:event_pk>/equipment/<uuid:item_pk>/note/", views.staff_equipment_note, name="staff_equipment_note"),

    # Admin portal
    path("admin-portal/", views.admin_dashboard, name="admin_dashboard"),
    path("admin-portal/events/new/", views.admin_event_create, name="admin_event_create"),
    path("admin-portal/events/<uuid:pk>/", views.admin_event_detail, name="admin_event_detail"),
    path("admin-portal/events/<uuid:pk>/assign-staff/", views.admin_assign_staff, name="admin_assign_staff"),
]
