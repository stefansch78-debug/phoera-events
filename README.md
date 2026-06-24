# Phoera Events Platform (Django)

A full-stack event management and ticketing platform for Phoera Cosmetics, built with Django 5, HTMX, and Tailwind CSS.

---

## Features

- **Public** — Browse events, purchase tickets via PayFast, receive email confirmation with QR codes
- **Staff portal** — Login, attendee check-in (live HTMX updates), equipment packing checklist with notes
- **Admin portal** — Event CRUD, ticket types, sales dashboard, equipment management, staff assignment

---

## Tech Stack

| Layer | Technology |
|---|---|
| Framework | Django 5.1 |
| Database | SQLite (dev) / PostgreSQL (prod) |
| Payments | PayFast (redirect + IPN) |
| Email | Resend API |
| QR Codes | `qrcode[pil]` |
| Interactivity | HTMX (no heavy JS framework) |
| Styling | Tailwind CSS (CDN Play) |

---

## Quick Start

### 1. Install Python 3.11+

Download from [python.org](https://www.python.org/downloads/).

### 2. Create virtual environment & install dependencies

```bash
cd phoera-events-django
python -m venv venv

# Windows:
venv\Scripts\activate

# macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure environment

```bash
copy .env.example .env        # Windows
# or
cp .env.example .env          # macOS/Linux
```

Edit `.env` with your credentials (Supabase/PostgreSQL, PayFast, Resend).

### 4. Run migrations

```bash
python manage.py migrate
```

### 5. Create your first admin user

```bash
python manage.py createsuperuser
```

Then set the role via Django shell:

```bash
python manage.py shell
```

```python
from core.models import User
u = User.objects.get(email='your@email.com')
u.role = 'admin'
u.save()
```

For staff users, set `role = 'staff'`.

### 6. Run the development server

```bash
python manage.py runserver
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000)

---

## URL Structure

| URL | Who | Description |
|---|---|---|
| `/` | Public | Upcoming events |
| `/events/<id>/` | Public | Event detail + ticket purchase |
| `/confirmation/<id>/` | Public | Post-payment confirmation |
| `/payfast/notify/` | PayFast | IPN webhook |
| `/tickets/<id>/verify/` | Anyone | QR ticket verification |
| `/login/` | All | Login |
| `/logout/` | All | Logout |
| `/staff/` | Staff | Assigned events dashboard |
| `/staff/events/<id>/attendees/` | Staff | Attendee check-in (HTMX) |
| `/staff/events/<id>/equipment/` | Staff | Equipment checklist (HTMX) |
| `/admin-portal/` | Admin | Dashboard |
| `/admin-portal/events/new/` | Admin | Create event |
| `/admin-portal/events/<id>/` | Admin | Edit event, attendees, equipment |
| `/django-admin/` | Superuser | Full Django admin |

---

## Equipment Checklist

Default equipment items are auto-seeded on event creation:

- **Shelter & Display**: Gazebo, weights, tables, table cloths
- **Branding**: Pull-up banners, backdrop, branded tablecloth
- **Payments**: Card machine, cash float, receipt printer
- **Technology**: Laptop/tablet, power banks, extension cord
- **Products**: Display stands, testers, bags, price tags
- **Staff**: Name badges, uniforms
- **Hygiene**: Hand sanitiser, makeup wipes, brush cleaner

Staff can tick items, add notes, and collapse/expand categories — all without page reloads (HTMX).

---

## PayFast Integration

- Uses redirect-based checkout (no card data touches your server)
- IPN webhook at `/payfast/notify/` confirms payment → issues tickets → sends email
- Configure `PAYFAST_SANDBOX=True` for testing with sandbox credentials (`10000100` / `46f0cd694581a`)

---

## Production Deployment

1. Set `DEBUG=False` and configure `DATABASE_URL` for PostgreSQL
2. Set `ALLOWED_HOSTS` to your domain
3. Run `python manage.py collectstatic`
4. Use `gunicorn phoera_events.wsgi:application`
5. Point a web server (nginx) at gunicorn
6. Set `PAYFAST_SANDBOX=False` and use live PayFast credentials
7. Ensure `/payfast/notify/` is publicly accessible for IPN
