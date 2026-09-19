#!/usr/bin/env python3
"""
Set the POS user passwords.

Nothing here has a default. This repository is public, and a script that
shipped working logins for every role meant anyone who read it knew how to sign
in to any deployment that had not changed them. A default password is a
published password.

Passwords and PINs are read from the environment, or typed when the script
runs. They are never printed back.

    SCOUTPOS_DB_PASSWORD=... \
    SCOUTPOS_ADMIN_PASSWORD=... SCOUTPOS_ADMIN_PIN=... \
    python3 set_passwords.py

Run it with no environment set and it will prompt for each one instead.
"""

import getpass
import os
import sys

import pymysql
from werkzeug.security import generate_password_hash

DB_HOST = os.environ.get('SCOUTPOS_DB_HOST', 'localhost')
DB_USER = os.environ.get('SCOUTPOS_DB_USER', 'root')
DB_NAME = os.environ.get('SCOUTPOS_DB_NAME', 'scout_guide_shop')

USERNAMES = ('admin', 'supervisor', 'cashier')


def required(env_name: str, prompt: str) -> str:
    """
    A secret from the environment, or typed in.

    getpass rather than input, so it does not end up in the terminal or in
    shell history.
    """
    value = os.environ.get(env_name)

    if value:
        return value

    if not sys.stdin.isatty():
        sys.exit(f'{env_name} is not set, and there is no terminal to ask on.')

    value = getpass.getpass(prompt)

    if not value:
        sys.exit('Nothing entered. No changes made.')

    return value


def main() -> int:
    print('Scout & Guide Shop - Password Setup')
    print('=' * 40)

    db_password = required('SCOUTPOS_DB_PASSWORD', 'MySQL password: ')

    users = []
    for name in USERNAMES:
        key = name.upper()
        users.append({
            'username': name,
            'password': required(f'SCOUTPOS_{key}_PASSWORD', f'Password for {name}: '),
            'pin': required(f'SCOUTPOS_{key}_PIN', f'PIN for {name}: '),
        })

    try:
        conn = pymysql.connect(host=DB_HOST, user=DB_USER, password=db_password,
                               database=DB_NAME)
        with conn.cursor() as cur:
            for u in users:
                cur.execute(
                    'UPDATE users SET password_hash=%s, pin_hash=%s WHERE username=%s',
                    (generate_password_hash(u['password']),
                     generate_password_hash(u['pin']),
                     u['username']))
                # The username only. Printing the password put it in the
                # terminal, the scrollback and any CI log that ran this.
                print(f"  set: {u['username']}")
        conn.commit()
        conn.close()
    except Exception as e:
        print(f'Error: {e}\n\nCheck MySQL is running and SCOUTPOS_DB_PASSWORD is right.')
        return 1

    print('\nDone. Admin: http://localhost:5000/admin | POS: http://localhost:5000/pos')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
