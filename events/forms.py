from django import forms
from .models import Event, TicketType, EquipmentItem


class TicketOrderForm(forms.Form):
    ticket_type_id = forms.UUIDField(widget=forms.HiddenInput)
    customer_name = forms.CharField(max_length=200, label="Full Name")
    customer_email = forms.EmailField(label="Email Address")
    customer_phone = forms.CharField(max_length=30, required=False, label="Phone Number")
    quantity = forms.IntegerField(min_value=1, max_value=10, initial=1, label="Quantity")


class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ["name", "description", "date", "end_date", "venue", "address", "banner_image_url", "is_published"]
        widgets = {
            "date": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "end_date": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.date:
            self.initial["date"] = self.instance.date.strftime("%Y-%m-%dT%H:%M")
        if self.instance and self.instance.end_date:
            self.initial["end_date"] = self.instance.end_date.strftime("%Y-%m-%dT%H:%M")


class TicketTypeForm(forms.ModelForm):
    class Meta:
        model = TicketType
        fields = ["name", "description", "price", "capacity"]


class EquipmentItemForm(forms.ModelForm):
    class Meta:
        model = EquipmentItem
        fields = ["category", "item_name", "quantity"]
