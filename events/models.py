import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone


class Event(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    date = models.DateTimeField()
    end_date = models.DateTimeField(null=True, blank=True)
    venue = models.CharField(max_length=200)
    address = models.CharField(max_length=300, blank=True)
    banner_image_url = models.URLField(blank=True)
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date"]

    def __str__(self):
        return self.name

    @property
    def total_capacity(self):
        return sum(tt.capacity for tt in self.ticket_types.all())

    @property
    def total_sold(self):
        return sum(tt.tickets_sold for tt in self.ticket_types.all())

    @property
    def total_available(self):
        return max(0, self.total_capacity - self.total_sold)

    @property
    def is_sold_out(self):
        return self.total_available == 0 and self.total_capacity > 0

    @property
    def lowest_price(self):
        prices = [tt.price for tt in self.ticket_types.all()]
        return min(prices) if prices else 0


class TicketType(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="ticket_types")
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=300, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    capacity = models.PositiveIntegerField(default=100)
    tickets_sold = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.event.name} - {self.name}"

    @property
    def available(self):
        return max(0, self.capacity - self.tickets_sold)

    @property
    def is_sold_out(self):
        return self.available == 0


class Order(models.Model):
    STATUS_PENDING = "pending"
    STATUS_PAID = "paid"
    STATUS_FAILED = "failed"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_PAID, "Paid"),
        (STATUS_FAILED, "Failed"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(Event, on_delete=models.PROTECT, related_name="orders")
    ticket_type = models.ForeignKey(TicketType, on_delete=models.PROTECT, related_name="orders")
    customer_name = models.CharField(max_length=200)
    customer_email = models.EmailField()
    customer_phone = models.CharField(max_length=30, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    payfast_payment_id = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Order {str(self.id)[:8]} - {self.customer_name}"

    @property
    def short_id(self):
        return str(self.id).split("-")[0].upper()

    def issue_tickets(self):
        for _ in range(self.quantity):
            Ticket.objects.create(
                order=self,
                event=self.event,
                customer_name=self.customer_name,
                customer_email=self.customer_email,
            )
        TicketType.objects.filter(pk=self.ticket_type_id).update(
            tickets_sold=models.F("tickets_sold") + self.quantity
        )


class Ticket(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="tickets")
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="tickets")
    customer_name = models.CharField(max_length=200)
    customer_email = models.EmailField()
    qr_code_token = models.UUIDField(default=uuid.uuid4, unique=True)
    checked_in = models.BooleanField(default=False)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    checked_in_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name="checked_in_tickets",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Ticket {str(self.id)[:8]} - {self.customer_name}"

    def toggle_check_in(self, user=None):
        self.checked_in = not self.checked_in
        self.checked_in_at = timezone.now() if self.checked_in else None
        self.checked_in_by = user if self.checked_in else None
        self.save(update_fields=["checked_in", "checked_in_at", "checked_in_by"])


class EquipmentItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="equipment_items")
    category = models.CharField(max_length=50, default="General")
    item_name = models.CharField(max_length=200)
    quantity = models.PositiveIntegerField(default=1)
    is_checked = models.BooleanField(default=False)
    checked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name="checked_equipment",
    )
    checked_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["category", "item_name"]

    def __str__(self):
        return f"{self.event.name} - {self.item_name}"

    def toggle(self, user=None):
        self.is_checked = not self.is_checked
        self.checked_at = timezone.now() if self.is_checked else None
        self.checked_by = user if self.is_checked else None
        self.save(update_fields=["is_checked", "checked_at", "checked_by"])


class StaffEventAssignment(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="event_assignments",
    )
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="staff_assignments")

    class Meta:
        unique_together = ("user", "event")

    def __str__(self):
        return f"{self.user} -> {self.event}"


DEFAULT_EQUIPMENT = [
    ("Shelter & Display", "Gazebo / Tent", 1),
    ("Shelter & Display", "Gazebo weights / anchors", 4),
    ("Shelter & Display", "Tables", 2),
    ("Shelter & Display", "Table cloths", 2),
    ("Branding", "Pull-up banners", 2),
    ("Branding", "Backdrop banner", 1),
    ("Branding", "Branded tablecloth", 1),
    ("Payments", "Card machine (Yoco/SnapScan)", 1),
    ("Payments", "Cash float", 1),
    ("Payments", "Receipt book / printer", 1),
    ("Technology", "Laptop / Tablet for check-in", 1),
    ("Technology", "Phone charger / power bank", 2),
    ("Technology", "Extension cord", 1),
    ("Products", "Product display stands", 3),
    ("Products", "Testers / demo products", 1),
    ("Products", "Bags / packaging", 50),
    ("Products", "Price tags / labels", 1),
    ("Staff", "Staff name badges", 1),
    ("Staff", "Uniforms / branded clothing", 1),
    ("Hygiene", "Hand sanitiser", 2),
    ("Hygiene", "Makeup wipes / cotton pads", 1),
    ("Hygiene", "Brush cleaner", 1),
]


def seed_default_equipment(event):
    items = [
        EquipmentItem(event=event, category=cat, item_name=name, quantity=qty)
        for cat, name, qty in DEFAULT_EQUIPMENT
    ]
    EquipmentItem.objects.bulk_create(items)
