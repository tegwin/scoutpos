# Scout & Guide Shop POS v2

## Setup

1. **Install**: `pip install -r requirements.txt`
2. **Database**: Run `database_schema.sql` in HeidiSQL
3. **Config**: set `SCOUTPOS_DB_PASSWORD` (and `DATABASE_URL` if not the default)
4. **Passwords**: `python set_passwords.py`
5. **Run**: `python start.py`

## Access

- **Admin**: http://localhost:5000/admin → sign in as `admin` with the password you set

There are no default passwords. `set_passwords.py` asks for each one, or reads
them from `SCOUTPOS_*` environment variables.
- **POS**: http://localhost:5000/pos → PIN `1234`

## Barcode Scanning

The POS supports USB barcode scanners in keyboard/wedge mode. When you scan:
- It searches by **Barcode** field first
- Then searches by **SKU** field (so SKU-based labels work too!)

**Important**: Make sure your barcode labels match either the Barcode OR SKU value in your product data.

## Features

- Product attributes (Size, Age, Gender, Type, Color) per category
- Multi-section stock (Scouts, Guides, Shared)
- Cash and card payments
- Transaction history with void capability
- Low stock alerts
