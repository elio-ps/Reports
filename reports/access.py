import functools

import flask
from flask_login import current_user, login_required
from sqlalchemy import select

from .extensions import db
from .models import Report


def admin_required(view):
    @functools.wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user.is_admin:
            flask.abort(403)
        return view(*args, **kwargs)
    return wrapper


def allowed_reports():
    query = select(Report)
    if not current_user.is_admin:
        query = query.where(Report.client_id == current_user.client_id)
    return query


def get_allowed_report_or_404(id):
    return db.first_or_404(allowed_reports().where(Report.id == id))
