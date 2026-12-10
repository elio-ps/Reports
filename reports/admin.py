import flask
from flask_login import current_user
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from . import validation
from .access import admin_required
from .extensions import db
from .models import ROLES, Client, User


def all_clients():
    return db.session.scalars(select(Client).order_by(Client.name)).all()


@admin_required
def clients():
    return flask.render_template("admin/clients.html", clients=all_clients())


def render_client_form(name, errors, client=None):
    return flask.render_template(
        "admin/client_form.html",
        name=name,
        errors=errors,
        client=client,
        limits=validation,
    ), 400 if errors else 200


def save_client(client, name):
    errors = validation.validate_client_name(name)
    if errors:
        return errors

    client.name = name
    try:
        db.session.add(client)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return {"name": "A client with this name already exists."}
    return {}


@admin_required
def new_client():
    if flask.request.method == "GET":
        return render_client_form("", {})

    name = flask.request.form.get("name", "").strip()
    errors = save_client(Client(), name)
    if errors:
        return render_client_form(name, errors)

    flask.flash("Client created successfully.")
    return flask.redirect(flask.url_for("clients"), code=303)


@admin_required
def edit_client(id):
    client = db.get_or_404(Client, id)

    if flask.request.method == "GET":
        return render_client_form(client.name, {}, client)

    name = flask.request.form.get("name", "").strip()
    errors = save_client(client, name)
    if errors:
        return render_client_form(name, errors, client)

    flask.flash("Client updated successfully.")
    return flask.redirect(flask.url_for("clients"), code=303)


@admin_required
def delete_client(id):
    client = db.get_or_404(Client, id)

    if client.users or client.reports:
        flask.flash(f"Client \"{client.name}\" still has {len(client.users)} account(s) "
                    f"and {len(client.reports)} report(s): it cannot be deleted.", "error")
        return flask.redirect(flask.url_for("clients"), code=303)

    db.session.delete(client)
    db.session.commit()
    flask.flash("Client deleted successfully.")
    return flask.redirect(flask.url_for("clients"), code=303)


@admin_required
def users():
    accounts = db.session.scalars(select(User).order_by(User.name)).all()
    return flask.render_template("admin/users.html", users=accounts)


def render_user_form(user, values, errors):
    return flask.render_template(
        "admin/user_form.html",
        user=user,
        values=values,
        errors=errors,
        roles=ROLES,
        clients=all_clients(),
    ), 400 if errors else 200


@admin_required
def edit_user(id):
    user = db.get_or_404(User, id)

    if flask.request.method == "GET":
        values = {"role": user.role, "client_id": str(user.client_id or "")}
        return render_user_form(user, values, {})

    values = {
        "role": flask.request.form.get("role", ""),
        "client_id": flask.request.form.get("client_id", ""),
    }
    errors = {}

    if values["role"] not in ROLES:
        errors["role"] = "Choose a role from the list."
    elif user.id == current_user.id and values["role"] != "admin":
        errors["role"] = "You cannot remove your own admin role."

    client = None
    if values["client_id"]:
        if values["client_id"].isdigit():
            client = db.session.get(Client, int(values["client_id"]))
        if client is None:
            errors["client_id"] = "Choose a client from the list."
    if values["role"] == "member" and client is None and "client_id" not in errors:
        errors["client_id"] = "A member must belong to a client."

    if errors:
        return render_user_form(user, values, errors)

    user.role = values["role"]
    user.client = client
    db.session.commit()
    flask.flash(f"Account of {user.name} updated successfully.")
    return flask.redirect(flask.url_for("users"), code=303)


@admin_required
def toggle_user(id):
    user = db.get_or_404(User, id)

    if user.id == current_user.id:
        flask.flash("You cannot disable your own account.", "error")
        return flask.redirect(flask.url_for("users"), code=303)

    user.is_active = not user.is_active
    db.session.commit()
    state = "enabled" if user.is_active else "disabled"
    flask.flash(f"Account of {user.name} {state}.")
    return flask.redirect(flask.url_for("users"), code=303)


def register_routes(app):
    app.add_url_rule("/admin/clients", "clients", clients)
    app.add_url_rule("/admin/clients/new", "new_client", new_client, methods=["GET", "POST"])
    app.add_url_rule("/admin/clients/<int:id>/edit", "edit_client", edit_client, methods=["GET", "POST"])
    app.add_url_rule("/admin/clients/<int:id>/delete", "delete_client", delete_client, methods=["POST"])
    app.add_url_rule("/admin/users", "users", users)
    app.add_url_rule("/admin/users/<int:id>/edit", "edit_user", edit_user, methods=["GET", "POST"])
    app.add_url_rule("/admin/users/<int:id>/toggle", "toggle_user", toggle_user, methods=["POST"])
