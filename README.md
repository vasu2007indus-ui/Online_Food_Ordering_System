# Online Food Ordering and Order Management System

A beginner-friendly Flask application for browsing a restaurant menu, placing
cash-on-delivery orders, tracking order progress, and managing restaurant
operations from an admin dashboard.

## Features

- Customer registration, sign-in, cart, checkout, order history, and tracking.
- Menu search, categories, food details, and availability controls.
- Admin tools for food, categories, customer accounts, orders, payments, and
  delivered-sales reports.
- About page and contact form. Contact form submissions are saved in SQLite and
  reviewed in the admin **Messages** inbox; the app does not send email.
- Password hashing and CSRF protection for forms.
- SQLite persistence and a Waitress production server option.

Checkout currently supports **Cash on Delivery only**. The payment status is
maintained by an admin; no card details or online payment gateway are used.

## Requirements

- Python 3.13 (the project was developed with Python 3.13.4).
- Windows PowerShell, VS Code, and an internet connection to install packages.

## Install and run on Windows

Open PowerShell in the project folder and run:

```powershell
py -3.13 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
} else {
    Write-Output ".env already exists; leaving it unchanged."
}
```

Generate a private Flask secret key:

```powershell
& .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

Open `.env` in VS Code and replace the `SECRET_KEY` placeholder with the
generated value. Keep `.env` private; it is excluded from Git.

Start the development server:

```powershell
& .\.venv\Scripts\python.exe run.py
```

Open <http://127.0.0.1:5000/>. The database is created under Flask's `instance`
folder when the application starts.

## Create the first admin account

With the project environment installed and `.env` configured, run this once:

```powershell
& .\.venv\Scripts\flask.exe --app run create-admin
```

Enter an email, name, and a unique password of at least 12 characters when
prompted. Then open <http://127.0.0.1:5000/admin/login>. Public customer
registration cannot create admin accounts.

## Run the tests

```powershell
& .\.venv\Scripts\python.exe -W error::ResourceWarning -m unittest discover -s tests -v
```

## Configuration

Values can be set in `.env` for local development or as environment variables
on the hosting service:

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Required secret used to sign sessions and CSRF tokens. Use a long, random value. |
| `FLASK_DEBUG` | Set to `false` in production. |
| `DATABASE_URL` | SQLAlchemy database URL. Defaults to SQLite in `instance/food_ordering.db`. |
| `DELIVERY_FEE` | Non-negative delivery fee with up to two decimal places. Defaults to `50.00`. |
| `CURRENCY_SYMBOL` | Price display symbol. Defaults to `₹`. |
| `SESSION_COOKIE_SECURE` | Set to `true` when the site is served over HTTPS. |

## Deploy to Render

This project includes a Render Blueprint in `render.yaml` and pins the runtime
to Python 3.13.4 in `.python-version`. The Blueprint configures Waitress, a
`/health` check, a generated secret key, HTTPS-only session cookies, and a
persistent disk for SQLite.

> **Cost and storage:** Render persistent disks require a paid web-service
> compute plan. The Blueprint selects the smallest currently documented paid
> plan and a 1 GB disk; check Render's current pricing before deploying. A
> service with a persistent disk runs as one instance and has brief downtime
> during deploys. Do not remove the disk or change its mount path after storing
> customer data without first backing up the database.

1. **Publish the project source.** Render deploys this Blueprint from a
   connected Git repository. Make sure the project files are committed and
   pushed to a private repository before connecting it to Render. Do not include
   `.env`, `.venv`, or the local `instance` database; `.gitignore` excludes them.
2. **Create the Render service.** In Render, choose **New → Blueprint**, connect
   the repository, and select the branch containing `render.yaml`. Review the
   service plan and persistent disk cost before confirming. The Blueprint
   creates the service with `PYTHON_VERSION=3.13.4`, `DATABASE_URL` pointing
   inside the mounted disk, and a Render-generated `SECRET_KEY`.
3. **Wait for the first deployment.** Render installs packages from
   `requirements.txt`, then starts the app with Waitress on Render's assigned
   port. HTTPS is provided by Render; `SESSION_COOKIE_SECURE` is enabled.
4. **Check the deployment.** Open the service URL and visit `/health`. A healthy
   application responds with `{"status":"ok"}`.
5. **Create the production admin.** In the Render service shell, run
   `flask --app run create-admin`, then sign in at `/admin/login`. Use a unique
   password of at least 12 characters.
6. **Back up production data.** SQLite is configured for one running service
   instance, not multiple replicas. Back up the database before schema changes
   or operational maintenance.

Nothing is deployed or billed by preparing these files. You must review and
confirm the service and disk plan in your own Render account. The application
creates missing tables at startup but does not include a general schema
migration framework; plan database migrations before evolving a production
database.

## Current operational limitations

- Payment collection is Cash on Delivery only; admins manually update payment
  status after confirming collection.
- Contact messages appear in the admin inbox. Replies are sent manually using
  the administrator's email application.
- Production deployment requires HTTPS, private environment variables, and
  persistent database storage from the hosting provider.
