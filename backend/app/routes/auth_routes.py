"""/api/auth - public login/registration plus the logged-in user's own profile."""
from app.controllers import auth_controller as c
from app.middleware.auth import role_required
from app.routes import make_blueprint, route

ANY_ROLE = ('admin', 'examiner', 'student')

ROUTES = [
    route('POST', '/login', c.login, 'Log in (any role) and receive a JWT', body='LoginInput',
          auth=False),
    route('POST', '/register', c.register, 'Student self-registration (returns a JWT)',
          body='RegistrationInput', auth=False),
    route('GET', '/me', role_required(*ANY_ROLE)(c.me), 'The logged-in user'),
    route('PUT', '/profile', role_required(*ANY_ROLE)(c.update_profile),
          'Update own profile and optionally the password', body='ProfileInput'),
    route('GET', '/meta', c.meta, 'Dropdown values: exam types and all statuses', auth=False),
]

auth_bp = make_blueprint('auth', '/api/auth', ROUTES, tag='Auth')
