import json
import logging
from django.shortcuts import render, get_object_or_404, redirect
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_http_methods, require_POST
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.db import transaction
from django.db.models import Sum, Count
from django.contrib import messages

from .models import Event, TicketType, Order, Ticket, EquipmentItem, StaffEventAssignment, seed_default_equipment
from .forms import TicketOrderForm, EventForm, TicketTypeForm, EquipmentItemForm
from .payfast import build_payfast_params, get_payfast_url, validate_ipn
from .email_utils import send_ticket_confirmation
from core.decorators import admin_required, staff_required

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# PUBLIC VIEWS
# ─────────────────────────────────────────────

def home(request):
    events = (
        Event.objects.filter(is_published=True, date__gte=timezone.now())
        .prefetch_related("ticket_types")
        .order_by("date")
    )
    return render(request, "public/home.html", {
        "events": events,
        "trust_badges": ["100% Vegan", "Cruelty-Free", "South African Brand", "100 000+ Happy Customers"],
    })


def event_detail(request, pk):
    event = get_object_or_404(Event, pk=pk, is_published=True)
    ticket_types = event.ticket_types.all()
    form = TicketOrderForm()
    return render(request, "public/event_detail.html", {
        "event": event,
        "ticket_types": ticket_types,
        "form": form,
        "qty_range": range(1, 11),
    })


@require_POST
def create_order(request, pk):
    event = get_object_or_404(Event, pk=pk, is_published=True)
    form = TicketOrderForm(request.POST)

    if not form.is_valid():
        ticket_types = event.ticket_types.all()
        return render(request, "public/event_detail.html", {
            "event": event,
            "ticket_types": ticket_types,
            "form": form,
        })

    data = form.cleaned_data
    ticket_type = get_object_or_404(TicketType, pk=data["ticket_type_id"], event=event)

    quantity = data["quantity"]
    if ticket_type.available < quantity:
        form.add_error("quantity", f"Only {ticket_type.available} ticket(s) remaining.")
        return render(request, "public/event_detail.html", {
            "event": event,
            "ticket_types": event.ticket_types.all(),
            "form": form,
        })

    total = ticket_type.price * quantity
    is_free = ticket_type.price == 0

    with transaction.atomic():
        order = Order.objects.create(
            event=event,
            ticket_type=ticket_type,
            customer_name=data["customer_name"],
            customer_email=data["customer_email"],
            customer_phone=data["customer_phone"],
            quantity=quantity,
            total_amount=total,
            payment_status=Order.STATUS_PAID if is_free else Order.STATUS_PENDING,
        )

        if is_free:
            order.issue_tickets()

    if is_free:
        try:
            send_ticket_confirmation(order)
        except Exception:
            pass
        return redirect("confirmation", pk=order.pk)

    # Paid: build PayFast params and redirect
    from django.conf import settings
    app_url = settings.APP_URL
    params = build_payfast_params(order, app_url)
    return render(request, "public/payfast_redirect.html", {
        "payfast_url": get_payfast_url(),
        "params": params,
    })


def confirmation(request, pk):
    order = get_object_or_404(Order, pk=pk)
    cancelled = request.GET.get("cancelled") == "true"
    return render(request, "public/confirmation.html", {
        "order": order,
        "cancelled": cancelled,
    })


@csrf_exempt
@require_POST
def payfast_notify(request):
    """PayFast IPN webhook."""
    params = {k: v for k, v in request.POST.items()}

    if not validate_ipn(params):
        logger.warning("Invalid PayFast IPN signature")
        return HttpResponse("Invalid signature", status=400)

    order_id = params.get("m_payment_id")
    payment_status = params.get("payment_status", "").upper()
    pf_payment_id = params.get("pf_payment_id", "")

    try:
        order = Order.objects.get(pk=order_id)
    except Order.DoesNotExist:
        return HttpResponse("Order not found", status=404)

    with transaction.atomic():
        if payment_status == "COMPLETE":
            order.payment_status = Order.STATUS_PAID
            order.payfast_payment_id = pf_payment_id
            order.save(update_fields=["payment_status", "payfast_payment_id"])

            if not order.tickets.exists():
                order.issue_tickets()
                try:
                    send_ticket_confirmation(order)
                except Exception:
                    pass

        elif payment_status in ("FAILED", "CANCELLED"):
            order.payment_status = (
                Order.STATUS_FAILED if payment_status == "FAILED" else Order.STATUS_CANCELLED
            )
            order.save(update_fields=["payment_status"])

    return HttpResponse("OK", status=200)


def ticket_verify(request, pk):
    """Simple ticket verification endpoint (used in QR code URL)."""
    ticket = get_object_or_404(Ticket, pk=pk)
    return render(request, "public/ticket_verify.html", {"ticket": ticket})


# ─────────────────────────────────────────────
# STAFF VIEWS
# ─────────────────────────────────────────────

@staff_required
def staff_dashboard(request):
    user = request.user
    if user.is_admin_user:
        events = Event.objects.prefetch_related("ticket_types").order_by("date")
    else:
        assigned_ids = StaffEventAssignment.objects.filter(user=user).values_list("event_id", flat=True)
        events = Event.objects.filter(pk__in=assigned_ids).prefetch_related("ticket_types").order_by("date")

    now = timezone.now()
    upcoming = [e for e in events if e.date >= now]
    past = [e for e in events if e.date < now]

    return render(request, "staff/dashboard.html", {
        "upcoming_events": upcoming,
        "past_events": past,
    })


@staff_required
def staff_attendees(request, event_pk):
    event = get_object_or_404(Event, pk=event_pk)
    _assert_staff_access(request.user, event)

    tickets = (
        Ticket.objects.filter(event=event)
        .select_related("order__ticket_type")
        .order_by("customer_name")
    )
    checked_in = tickets.filter(checked_in=True).count()

    return render(request, "staff/attendees.html", {
        "event": event,
        "tickets": tickets,
        "checked_in": checked_in,
        "total": tickets.count(),
    })


@staff_required
@require_POST
def staff_checkin_toggle(request, event_pk, ticket_pk):
    """HTMX endpoint: toggle check-in status for a ticket."""
    event = get_object_or_404(Event, pk=event_pk)
    _assert_staff_access(request.user, event)

    ticket = get_object_or_404(Ticket, pk=ticket_pk, event=event)
    ticket.toggle_check_in(user=request.user)

    return render(request, "staff/partials/attendee_row.html", {
        "ticket": ticket,
        "event": event,
    })


@staff_required
def staff_equipment(request, event_pk):
    event = get_object_or_404(Event, pk=event_pk)
    _assert_staff_access(request.user, event)

    items = event.equipment_items.all()
    categories = {}
    for item in items:
        categories.setdefault(item.category, []).append(item)

    checked_count = items.filter(is_checked=True).count()

    return render(request, "staff/equipment.html", {
        "event": event,
        "categories": categories,
        "checked_count": checked_count,
        "total": items.count(),
    })


@staff_required
@require_POST
def staff_equipment_toggle(request, event_pk, item_pk):
    """HTMX endpoint: toggle an equipment item."""
    event = get_object_or_404(Event, pk=event_pk)
    _assert_staff_access(request.user, event)

    item = get_object_or_404(EquipmentItem, pk=item_pk, event=event)
    item.toggle(user=request.user)

    return render(request, "staff/partials/equipment_item.html", {
        "item": item,
        "event": event,
    })


@staff_required
@require_POST
def staff_equipment_note(request, event_pk, item_pk):
    """HTMX endpoint: save a note on an equipment item."""
    event = get_object_or_404(Event, pk=event_pk)
    _assert_staff_access(request.user, event)

    item = get_object_or_404(EquipmentItem, pk=item_pk, event=event)
    note = request.POST.get("notes", "").strip()
    item.notes = note
    item.save(update_fields=["notes"])

    return render(request, "staff/partials/equipment_item.html", {
        "item": item,
        "event": event,
    })


def _assert_staff_access(user, event):
    if user.is_admin_user:
        return
    if not StaffEventAssignment.objects.filter(user=user, event=event).exists():
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied


# ─────────────────────────────────────────────
# ADMIN PORTAL VIEWS
# ─────────────────────────────────────────────

@admin_required
def admin_dashboard(request):
    events = Event.objects.prefetch_related("ticket_types").order_by("-date")
    total_tickets = Ticket.objects.count()
    checked_in = Ticket.objects.filter(checked_in=True).count()
    revenue = Order.objects.filter(payment_status=Order.STATUS_PAID).aggregate(
        total=Sum("total_amount")
    )["total"] or 0

    now = timezone.now()
    return render(request, "admin_portal/dashboard.html", {
        "events": events,
        "upcoming_events": [e for e in events if e.date >= now],
        "past_events": [e for e in events if e.date < now],
        "total_tickets": total_tickets,
        "checked_in": checked_in,
        "revenue": revenue,
    })


@admin_required
def admin_event_create(request):
    form = EventForm()
    seed = True

    if request.method == "POST":
        form = EventForm(request.POST)
        seed = request.POST.get("seed_equipment") == "on"
        if form.is_valid():
            event = form.save()
            # Process ticket types from dynamic form fields
            _save_ticket_types_from_post(request.POST, event)
            if seed:
                seed_default_equipment(event)
            messages.success(request, f"Event '{event.name}' created successfully!")
            return redirect("admin_event_detail", pk=event.pk)

    return render(request, "admin_portal/event_form.html", {
        "form": form,
        "seed": seed,
        "is_create": True,
    })


@admin_required
def admin_event_detail(request, pk):
    event = get_object_or_404(Event, pk=pk)
    form = EventForm(instance=event)
    ticket_types = event.ticket_types.all()
    equipment = event.equipment_items.all()
    orders = (
        Order.objects.filter(event=event, payment_status=Order.STATUS_PAID)
        .select_related("ticket_type")
        .prefetch_related("tickets")
        .order_by("-created_at")
    )

    total_revenue = sum(o.total_amount for o in orders)
    checked_in = Ticket.objects.filter(event=event, checked_in=True).count()
    total_tickets = Ticket.objects.filter(event=event).count()

    equip_form = EquipmentItemForm()

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "update_event":
            form = EventForm(request.POST, instance=event)
            if form.is_valid():
                form.save()
                messages.success(request, "Event updated.")
                return redirect("admin_event_detail", pk=event.pk)

        elif action == "add_equipment":
            equip_form = EquipmentItemForm(request.POST)
            if equip_form.is_valid():
                item = equip_form.save(commit=False)
                item.event = event
                item.save()
                messages.success(request, f"Added '{item.item_name}'.")
                return redirect("admin_event_detail", pk=event.pk)

        elif action == "delete_equipment":
            item_id = request.POST.get("item_id")
            EquipmentItem.objects.filter(pk=item_id, event=event).delete()
            return redirect("admin_event_detail", pk=event.pk)

        elif action == "add_ticket_type":
            tt_form = TicketTypeForm(request.POST)
            if tt_form.is_valid():
                tt = tt_form.save(commit=False)
                tt.event = event
                tt.save()
                messages.success(request, f"Ticket type '{tt.name}' added.")
                return redirect("admin_event_detail", pk=event.pk)

        elif action == "delete_ticket_type":
            tt_id = request.POST.get("tt_id")
            TicketType.objects.filter(pk=tt_id, event=event).delete()
            return redirect("admin_event_detail", pk=event.pk)

    categories = {}
    for item in equipment:
        categories.setdefault(item.category, []).append(item)

    return render(request, "admin_portal/event_detail.html", {
        "event": event,
        "form": form,
        "ticket_types": ticket_types,
        "orders": orders,
        "equipment_by_category": categories,
        "equip_form": equip_form,
        "tt_form": TicketTypeForm(),
        "total_revenue": total_revenue,
        "checked_in": checked_in,
        "total_tickets": total_tickets,
    })


@admin_required
@require_POST
def admin_assign_staff(request, pk):
    event = get_object_or_404(Event, pk=pk)
    from core.models import User
    user_id = request.POST.get("user_id")
    if user_id:
        try:
            user = User.objects.get(pk=user_id)
            StaffEventAssignment.objects.get_or_create(user=user, event=event)
            messages.success(request, f"{user.email} assigned to event.")
        except User.DoesNotExist:
            pass
    return redirect("admin_event_detail", pk=event.pk)


def _save_ticket_types_from_post(post_data, event):
    """Parse ticket type rows from the event create form."""
    i = 0
    while f"tt_name_{i}" in post_data:
        name = post_data.get(f"tt_name_{i}", "").strip()
        if name:
            TicketType.objects.create(
                event=event,
                name=name,
                description=post_data.get(f"tt_desc_{i}", ""),
                price=float(post_data.get(f"tt_price_{i}", 0) or 0),
                capacity=int(post_data.get(f"tt_capacity_{i}", 100) or 100),
            )
        i += 1
