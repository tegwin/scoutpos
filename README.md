# Scout & Guide Shop POS v2

## Setup

1. **Install**: `pip install -r requirements.txt`
2. **Database**: Run `database_schema.sql` in HeidiSQL
3. **Config**: Edit MySQL password in `start.py` (line 31) and `set_passwords.py` (line 8)
4. **Passwords**: `python set_passwords.py`
5. **Run**: `python start.py`

## Access

- **Admin**: http://localhost:5000/admin → `admin` / `admin123`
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
