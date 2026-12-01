# Vehicle Service Management System

A local web application for booking vehicle service, managing service work, and viewing invoices. It is built with Python, Flask, SQLite, HTML, Jinja, and Bootstrap 5.

## Features

- Customer registration and login; admin login and account setup.
- Customers register vehicles, book appointments, view service history, and access their own invoices.
- Admins manage mechanics, appointments, service orders, labour, spare parts, stock, and inspections.
- Completed service orders can be invoiced. Admins set invoice status to **Paid** or **Pending**.
- Customers can print invoices and submit service feedback. Admins can view a basic operations report.

Prices are entered in rupees and stored as integer paise. Invoice part prices are saved when an invoice is created.

## Team members and responsibilities

| Member | Contribution area |
|---|---|
| Justin Biju | Registration, login, roles, and authorization |
| Joel Jose Manoj | Vehicle registration, appointment booking, and ownership checks |
| Manish Chaudhary | Mechanics, service orders, labour, spare parts, stock, and service completion |
| Kedari Rithik Nandhan | Invoice generation, payment status, and customer invoice access |

## System requirements

- Windows 10 or 11
- Python 3.11 or 3.12 recommended
- PowerShell
- Internet access during setup for Python packages and Bootstrap styling

The app uses SQLite, which is included with Python; no separate database server is needed.

## Setup

Open PowerShell in the project root (the folder containing this README) and run:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If Python 3.11 is not installed, use `py -3.12` instead. If PowerShell blocks virtual-environment activation, run the commands below for the current terminal, then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

## Configuration

The application reads these optional environment variables:

| Variable | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | Flask session signing key | Development-only value; set your own for regular use |
| `DATABASE_PATH` | SQLite database file path | `app/service.db` |

## Initialize the database and create an admin

Run these commands from the project root with `.venv` activated:

```powershell
flask --app app init-db
flask --app app create-admin
```

The admin command prompts for a name, email, and password. For a local demonstration, you can use a placeholder email such as `demo.admin@example.test` and a password you choose. Public registration creates customer accounts only; use an example such as `demo.customer@example.test` when registering a demo customer in the app.

The database is stored in `app/service.db` by default and remains after the server stops. Running `init-db` again creates missing tables and applies supported schema updates; it does not clear existing user or service records. Do not delete the database if you need to keep its data.

## Run the application

From the project root, with `.venv` activated:

```powershell
flask --app app run
```

Open <http://127.0.0.1:5000> in a browser. Stop the local server with **Ctrl+C** in PowerShell.

## Run tests

Install the project requirements first and run tests from the project root:

```powershell
python -m pytest -q tests
```

This command runs the project tests under `tests/` and avoids collecting unrelated files under `work/`.

## Troubleshooting

- **`No module named flask` or `No module named pytest`:** activate `.venv`, then run `python -m pip install -r requirements.txt` again.
- **The wrong Python version is used:** check `python --version` after activation. Recreate the environment with `py -3.11 -m venv .venv` if needed. Close processes using the environment before recreating it.
- **`Permission denied` while creating `.venv`:** close VS Code terminals or Python processes using `.venv`, then retry. If the environment is unusable, remove the `.venv` folder from the project root and recreate it.
- **Tests collect errors from `work/`:** run `python -m pytest -q tests` from the project root, not bare `pytest`.
- **Changes to tables do not appear:** run `flask --app app init-db` again. The initializer preserves existing records.
- **Bootstrap styling is missing:** the pages load Bootstrap from a CDN, so check the internet connection. The Flask app itself runs locally.
- **Login page appears after restarting:** this is normal; the browser session may have ended. Sign in again. The account and application records remain in the SQLite database.

## Project structure

```text
app/
  __init__.py       Flask app factory, shared routes, and CLI commands
  auth.py           Registration, login, logout, and access rules
  booking.py        Vehicles, appointments, and customer history
  service.py        Mechanics, service orders, labour, parts, and stock
  inspections.py    Inspection checklist workflow
  invoices.py       Invoices, payment status, printing, and feedback
  reports.py        Basic admin operations report
  db.py             SQLite schema and database helpers
  common.py         Shared page and currency helpers
  templates/        Jinja HTML templates
docs/               Requirements, design, test, and project documents
tests/              Automated tests
requirements.txt    Python dependencies
```
