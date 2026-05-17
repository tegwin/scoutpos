#!/usr/bin/env python3
"""Set passwords for Scout & Guide Shop POS users"""
import pymysql
from werkzeug.security import generate_password_hash

DB_HOST = 'localhost'
DB_USER = 'root'
DB_PASSWORD = 'password'  # <-- CHANGE THIS
DB_NAME = 'scout_guide_shop'

USERS = [
    {'username': 'admin', 'password': 'admin123', 'pin': '1234'},
    {'username': 'supervisor', 'password': 'super123', 'pin': '5678'},
    {'username': 'cashier', 'password': 'cash123', 'pin': '0000'}
]

def main():
    print("Scout & Guide Shop - Password Setup")
    print("=" * 40)
    try:
        conn = pymysql.connect(host=DB_HOST, user=DB_USER, password=DB_PASSWORD, database=DB_NAME)
        with conn.cursor() as cur:
            for u in USERS:
                cur.execute("UPDATE users SET password_hash=%s, pin_hash=%s WHERE username=%s",
                    (generate_password_hash(u['password']), generate_password_hash(u['pin']), u['username']))
                print(f"✓ {u['username']} - Password: {u['password']}, PIN: {u['pin']}")
        conn.commit()
        conn.close()
        print("\nDone! Admin: http://localhost:5000/admin | POS: http://localhost:5000/pos")
    except Exception as e:
        print(f"Error: {e}\n\nCheck MySQL is running and DB_PASSWORD is correct.")
        return 1
    return 0

if __name__ == '__main__':
    exit(main())
