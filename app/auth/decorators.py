"""
Credit Pulse V2 - Role-based access decorators.

login_required from flask_login already covers "must be logged in".
These two add the role check on top of it.
"""
import functools
from flask import abort
from flask_login import current_user, login_required


def admin_required(view):
    @functools.wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_active:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def super_admin_required(view):
    @functools.wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_super_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapped
