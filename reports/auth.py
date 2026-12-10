import flask
from flask_login import current_user, login_user, logout_user
from sqlalchemy import select
from werkzeug.security import check_password_hash

from .extensions import db, login_manager
from .models import User

LOGIN_ERROR = "Invalid email or password."


@login_manager.user_loader
def load_user(user_id):
    user = db.session.get(User, int(user_id))
    if user is None or not user.is_active:
        return None
    return user


@login_manager.unauthorized_handler
def unauthorized():
    if flask.request.path.startswith("/api/"):
        return flask.jsonify(error="Authentication required."), 401
    flask.flash("Please log in to access this page.", "error")
    return flask.redirect(flask.url_for("login"))


def login():
    if current_user.is_authenticated:
        return flask.redirect(flask.url_for("reports"))

    email = ""
    if flask.request.method == "POST":
        email = flask.request.form.get("email", "").strip().lower()
        password = flask.request.form.get("password", "")
        user = db.session.scalar(select(User).where(User.email == email))

        if (user is not None and user.is_active
                and check_password_hash(user.password_hash, password)):
            login_user(user)
            flask.flash(f"Welcome, {user.name}.")
            return flask.redirect(flask.url_for("reports"), code=303)

        return flask.render_template("login.html", email=email, error=LOGIN_ERROR), 401

    return flask.render_template("login.html", email=email, error=None)


def logout():
    logout_user()
    flask.flash("You are logged out.")
    return flask.redirect(flask.url_for("login"), code=303)


def register_routes(app):
    app.add_url_rule("/login", "login", login, methods=["GET", "POST"])
    app.add_url_rule("/logout", "logout", logout, methods=["POST"])
