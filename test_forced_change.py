"""
Scout & Guide Shop POS - starting credentials cannot be kept

This repository is public. It used to ship a working password and PIN for
every role, which meant anyone who read it could sign in to any till that had
not changed them - and a default is precisely what nobody changes.

What is asserted here is the fix: a starting password gets you to the change
form and nowhere else, the old one stops working the moment a new one is set,
and the break-glass account is exempt because its password was chosen
deliberately rather than shipped.

    python3 test_forced_change.py
"""

import os
import secrets
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

os.environ.setdefault('DATABASE_URL', 'sqlite:///:memory:')
os.environ.setdefault('SECRET_KEY', secrets.token_urlsafe(32))

failures = []


def check(condition, description):
    print(f"  {'pass' if condition else 'FAIL'}  {description}")
    if not condition:
        failures.append(description)


def a_password():
    return 'pw-' + secrets.token_urlsafe(20)


def main():
    import start
    from werkzeug.security import generate_password_hash

    app = start.app
    app.config['TESTING'] = True
    db = start.db

    with app.app_context():
        db.create_all()

        shipped = a_password()
        user = start.User(username='admin', first_name='A', last_name='B',
                          role=start.UserRole.ADMIN, is_active=True,
                          password_hash=generate_password_hash(shipped),
                          pin_hash=generate_password_hash('9137'))
        db.session.add(user)
        db.session.commit()
        user_id = user.id

    client = app.test_client()

    print("Signing in with the password it was set up with:")
    r = client.post('/admin/login', json={'username': 'admin', 'password': shipped})
    body = r.get_json()
    check(body.get('redirect') == '/change-password',
          "goes to the change form, not the dashboard")

    check(client.get('/admin/', follow_redirects=False).status_code == 302,
          "and the admin pages are still shut")

    print("\nThe new password has to be a real change:")
    r = client.post('/change-password', json={'new_password': shipped,
                                              'confirm_password': shipped})
    check(r.status_code == 400 and 'signed in with' in r.get_json()['error'],
          "reusing the starting password is refused")

    short = 'short'
    r = client.post('/change-password', json={'new_password': short,
                                              'confirm_password': short})
    check(r.status_code == 400, "a short password is refused")

    chosen = a_password()
    r = client.post('/change-password', json={'new_password': chosen,
                                              'confirm_password': a_password()})
    check(r.status_code == 400, "a mismatched confirmation is refused")

    print("\nOnce changed:")
    r = client.post('/change-password', json={'new_password': chosen,
                                              'confirm_password': chosen})
    check(r.get_json().get('redirect') == '/admin/', "it is accepted")
    check(client.get('/admin/', follow_redirects=False).status_code == 200,
          "and the admin pages open")

    print("\nThe password it shipped with:")
    stale = app.test_client()
    r = stale.post('/admin/login', json={'username': 'admin', 'password': shipped})
    check(r.status_code == 401, "no longer signs anybody in at all")
    check(stale.get('/admin/', follow_redirects=False).status_code == 302,
          "and reaches nothing")

    fresh = app.test_client()
    r = fresh.post('/admin/login', json={'username': 'admin', 'password': chosen})
    check(r.get_json().get('redirect') == '/admin/',
          "while the chosen one goes straight in, with no second prompt")

    print("\nThe till PIN, the same way:")
    till = app.test_client()
    r = till.post('/pos/login', json={'pin': '9137'})
    check(r.get_json().get('redirect') == '/change-pin',
          "a starting PIN goes to the change form")
    check(till.get('/pos/', follow_redirects=False).status_code == 302,
          "and the till is shut")

    for bad, why in (('9137', 'the PIN it was set up with'),
                     ('1111', 'four of the same digit'),
                     ('1234', 'the most guessed PIN there is'),
                     ('12', 'the wrong length'),
                     ('abcd', 'not digits')):
        r = till.post('/change-pin', json={'new_pin': bad, 'confirm_pin': bad})
        if r.status_code != 400:
            check(False, f'accepted {why}')
            break
    else:
        check(True, "refuses a reused, repeated, obvious, short or non-numeric PIN")

    r = till.post('/change-pin', json={'new_pin': '4821', 'confirm_pin': '4821'})
    check(r.get_json().get('redirect') == '/pos/', "a real PIN is accepted")
    check(till.get('/pos/', follow_redirects=False).status_code == 200,
          "and the till opens")

    stale_pin = app.test_client()
    stale_pin.post('/pos/login', json={'pin': '9137'})
    check(stale_pin.get('/pos/', follow_redirects=False).status_code == 302,
          "the old PIN no longer works")

    print("\nThe change form cannot be used without signing in first:")
    stranger = app.test_client()
    r = stranger.post('/change-password', json={'new_password': a_password(),
                                                'confirm_password': a_password()},
                      follow_redirects=False)
    check(r.status_code == 302, "posting to it with no session goes back to the login")

    with app.app_context():
        still = start.User.query.get(user_id)
        check(still.check_password(chosen),
              "and the password is untouched by that attempt")

    print("\nThe break-glass account:")
    with app.app_context():
        emergency = a_password()
        os.environ['SCOUTPOS_BREAKGLASS_PASSWORD'] = emergency
        start.ensure_break_glass()

        bg = start.User.query.filter_by(username='breakglass').first()
        check(bg is not None, "is created from the environment")
        check(bg.is_break_glass, "is marked as the emergency account")
        check(not bg.must_change_password,
              "is not asked to change a password that was chosen deliberately")
        check(bg.pin_hash is None, "has no till PIN")

    emergency_client = app.test_client()
    r = emergency_client.post('/admin/login', json={'username': 'breakglass',
                                                    'password': emergency})
    check(r.get_json().get('redirect') == '/admin/',
          "signs straight in, which is the point of it")

    with app.app_context():
        rotated = a_password()
        os.environ['SCOUTPOS_BREAKGLASS_PASSWORD'] = rotated
        start.ensure_break_glass()

    r = app.test_client().post('/admin/login', json={'username': 'breakglass',
                                                     'password': rotated})
    check(r.get_json().get('redirect') == '/admin/',
          "changing the variable and restarting rotates it")

    r = app.test_client().post('/admin/login', json={'username': 'breakglass',
                                                     'password': emergency})
    check(r.status_code == 401, "and the previous one stops working")

    with app.app_context():
        os.environ.pop('SCOUTPOS_BREAKGLASS_PASSWORD', None)
        start.ensure_break_glass()
        check(start.User.query.filter_by(username='breakglass').first() is not None,
              "an unset variable leaves the existing account alone rather than "
              "deleting it")


if __name__ == '__main__':
    print("Forced credential change checks\n")
    main()
    print()

    if failures:
        print(f"{len(failures)} check(s) failed.")
        sys.exit(1)

    print("All forced-change checks passed.")
