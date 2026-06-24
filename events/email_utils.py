import io
import base64
import logging
from django.conf import settings

logger = logging.getLogger(__name__)


def generate_qr_data_url(data: str, size: int = 200) -> str:
    """Return a base64-encoded PNG data URL for the given QR content."""
    try:
        import qrcode
        from PIL import Image

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=2,
        )
        qr.add_data(data)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#1A1A1A", back_color="white")
        img = img.resize((size, size), Image.LANCZOS)

        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
        return f"data:image/png;base64,{b64}"
    except Exception as exc:
        logger.error("QR code generation failed: %s", exc)
        return ""


def send_ticket_confirmation(order):
    """Send a ticket confirmation email with QR codes embedded."""
    if not settings.RESEND_API_KEY:
        logger.warning("RESEND_API_KEY not set — skipping confirmation email.")
        return

    try:
        import resend

        resend.api_key = settings.RESEND_API_KEY
        app_url = settings.APP_URL

        ticket_html_parts = []
        for ticket in order.tickets.all():
            verify_url = f"{app_url}/tickets/{ticket.id}/verify/"
            qr_data_url = generate_qr_data_url(verify_url, size=160)
            ticket_html_parts.append(f"""
                <div style="text-align:center;margin:16px 0;padding:16px;border:1px solid #E8D8DC;">
                    {"<img src='" + qr_data_url + "' width='160' height='160' alt='QR Code' />" if qr_data_url else ""}
                    <p style="font-family:monospace;font-size:11px;color:#6B5B5F;margin-top:8px;">
                        {str(ticket.qr_code_token).upper()}
                    </p>
                </div>
            """)

        from django.utils.formats import date_format
        event_date = date_format(order.event.date, "l, j F Y")
        event_time = date_format(order.event.date, "H:i")

        html = f"""
<!DOCTYPE html><html><head><meta charset="utf-8"/></head>
<body style="font-family:sans-serif;background:#FAF7F5;margin:0;padding:0;">
  <div style="max-width:600px;margin:0 auto;background:#fff;border:1px solid #E8D8DC;">
    <div style="background:#1A1A1A;padding:24px;text-align:center;">
      <h1 style="color:#C97B8A;font-size:22px;margin:0;letter-spacing:4px;">PHOERA EVENTS</h1>
    </div>
    <div style="padding:32px;">
      <h2 style="color:#1A1A1A;">You're all set! 🎉</h2>
      <p style="color:#6B5B5F;">Hi {order.customer_name}, your tickets are confirmed.</p>
      <div style="background:#FAF7F5;padding:16px;margin:24px 0;border-left:3px solid #C97B8A;">
        <h3 style="margin:0 0 12px;color:#1A1A1A;">{order.event.name}</h3>
        <p style="margin:4px 0;color:#6B5B5F;font-size:14px;">📅 {event_date} at {event_time}</p>
        <p style="margin:4px 0;color:#6B5B5F;font-size:14px;">📍 {order.event.venue}</p>
        <p style="margin:4px 0;color:#6B5B5F;font-size:14px;">🎟 {order.quantity}× {order.ticket_type.name}</p>
        <p style="margin:4px 0;color:#6B5B5F;font-size:14px;">💳 R{order.total_amount:.2f} {'(Free)' if order.total_amount == 0 else 'paid'}</p>
      </div>
      <p style="color:#1A1A1A;font-weight:bold;">Your QR Ticket(s) — show at the door:</p>
      {"".join(ticket_html_parts)}
      <p style="color:#6B5B5F;font-size:13px;margin-top:24px;">
        Questions? Email us at
        <a href="mailto:{settings.DEFAULT_FROM_EMAIL}" style="color:#C97B8A;">{settings.DEFAULT_FROM_EMAIL}</a>
      </p>
    </div>
    <div style="background:#1A1A1A;padding:16px;text-align:center;">
      <p style="color:rgba(255,255,255,0.3);font-size:12px;margin:0;">
        © Phoera Cosmetics · South Africa
      </p>
    </div>
  </div>
</body></html>
        """

        resend.Emails.send({
            "from": settings.DEFAULT_FROM_EMAIL,
            "to": [order.customer_email],
            "subject": f"Your tickets for {order.event.name} — Phoera Events",
            "html": html,
        })
        logger.info("Confirmation email sent to %s for order %s", order.customer_email, order.id)

    except Exception as exc:
        logger.error("Failed to send confirmation email for order %s: %s", order.id, exc)
