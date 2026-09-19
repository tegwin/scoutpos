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

## Credentials

**There are no default passwords.** `set_passwords.py` asks for each one, or
reads them from `SCOUTPOS_*` environment variables.

### First sign-in

Any account created by the setup script has to choose its own credentials
before it can do anything else:

- An admin signing in with the password it was set up with lands on **Choose a
  password** and nowhere else. The admin pages stay shut until it is changed,
  and the old password stops working immediately.
- The same at the till: a starting PIN goes to **Choose a PIN**. `1234`, four
  of the same digit, and a PIN somebody else already uses are all refused —
  PINs identify the user on their own here, so two people cannot share one.

This is why the published starting passwords could not simply be deleted and
forgotten: a till installed months ago still had them. Anything that predates
this version is marked as needing a change on the next start.

### The break-glass account

One account exists so somebody can always get in when the others are locked
out, forgotten, or the person who set them up has left.

```bash
export SCOUTPOS_BREAKGLASS_PASSWORD='...'     # at least 12 characters
export SCOUTPOS_BREAKGLASS_USERNAME=breakglass   # optional
```

It is created on start, given the ADMIN role, and is the one account never
asked to change its password — because that password was chosen deliberately
rather than shipped.

**Where to keep it.** In your password manager, as its own item, named for the
site it belongs to. Not in this repository, not in a `.env` that gets committed,
and not in a chat message. The application only ever stores its hash.

**To rotate it:** change the variable and restart. The previous password stops
working at once.

**If the variable is unset**, no account is created, and an existing one is left
alone rather than deleted — so unsetting it by accident does not lock everybody
out. It also means the account can only be created by somebody who can already
set environment variables on the server.
