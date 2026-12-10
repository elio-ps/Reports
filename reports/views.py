import flask
from flask_login import current_user, login_required
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from . import validation
from .access import admin_required, allowed_reports, get_allowed_report_or_404
from .data import ISEN_LOCATION
from .extensions import db
from .models import Report, ReportType


def home():
    return flask.render_template("index.html")


@login_required
def reports():
    query = allowed_reports().order_by(Report.id)

    selected = flask.request.args.get("type", "")
    if selected == "none":
        query = query.where(Report.type_id.is_(None))
    elif selected.isdigit():
        query = query.where(Report.type_id == int(selected))

    return flask.render_template(
        "list.html",
        reports=db.session.scalars(query).all(),
        types=all_types(),
        selected=selected,
    )


@login_required
def report(id):
    element = get_allowed_report_or_404(id)
    return flask.render_template("detail.html", report=element)


def all_types():
    return db.session.scalars(select(ReportType).order_by(ReportType.label)).all()


def read_report_form():
    values = {
        "title": flask.request.form.get("title", "").strip(),
        "description": flask.request.form.get("description", "").strip(),
        "type_id": flask.request.form.get("type_id", ""),
    }
    errors = validation.validate_report(values["title"], values["description"])

    report_type = None
    if values["type_id"]:
        if values["type_id"].isdigit():
            report_type = db.session.get(ReportType, int(values["type_id"]))
        if report_type is None:
            errors["type_id"] = "Choose a type from the list."

    return values, errors, report_type


def render_report_form(values, errors, report=None):
    return flask.render_template(
        "form.html",
        values=values,
        errors=errors,
        report=report,
        types=all_types(),
        limits=validation,
    ), 400 if errors else 200


@login_required
def new_report():
    if current_user.client is None:
        flask.flash("Your account is not attached to a client: "
                    "you cannot create a report.", "error")
        return flask.redirect(flask.url_for("reports"), code=303)

    if flask.request.method == "GET":
        return render_report_form({"title": "", "description": "", "type_id": ""}, {})

    values, errors, report_type = read_report_form()
    if errors:
        return render_report_form(values, errors)

    created = Report(title=values["title"], description=values["description"],
                     type=report_type, client=current_user.client)
    try:
        db.session.add(created)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        errors["form"] = "Unable to save this report with these values."
        return render_report_form(values, errors)

    flask.flash("Report created successfully.")
    return flask.redirect(flask.url_for("report", id=created.id), code=303)


@login_required
def edit_report(id):
    element = get_allowed_report_or_404(id)

    if flask.request.method == "GET":
        values = {
            "title": element.title,
            "description": element.description,
            "type_id": str(element.type_id or ""),
        }
        return render_report_form(values, {}, element)

    values, errors, report_type = read_report_form()
    if errors:
        return render_report_form(values, errors, element)

    element.title = values["title"]
    element.description = values["description"]
    element.type = report_type
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        errors["form"] = "Unable to save this report with these values."
        return render_report_form(values, errors, element)

    flask.flash("Report updated successfully.")
    return flask.redirect(flask.url_for("report", id=element.id), code=303)


@login_required
def delete_report(id):
    element = get_allowed_report_or_404(id)
    db.session.delete(element)
    db.session.commit()
    flask.flash("Report deleted successfully.")
    return flask.redirect(flask.url_for("reports"), code=303)


@login_required
def types():
    return flask.render_template("types.html", types=all_types())


def render_type_form(label, errors, report_type=None):
    return flask.render_template(
        "type_form.html",
        label=label,
        errors=errors,
        report_type=report_type,
        limits=validation,
    ), 400 if errors else 200


def save_type(report_type, label):
    errors = validation.validate_type_label(label)
    if errors:
        return errors

    report_type.label = label
    try:
        db.session.add(report_type)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return {"label": "A type with this label already exists."}
    return {}


@admin_required
def new_type():
    if flask.request.method == "GET":
        return render_type_form("", {})

    label = flask.request.form.get("label", "").strip()
    errors = save_type(ReportType(), label)
    if errors:
        return render_type_form(label, errors)

    flask.flash("Type created successfully.")
    return flask.redirect(flask.url_for("types"), code=303)


@admin_required
def edit_type(id):
    element = db.get_or_404(ReportType, id)

    if flask.request.method == "GET":
        return render_type_form(element.label, {}, element)

    label = flask.request.form.get("label", "").strip()
    errors = save_type(element, label)
    if errors:
        return render_type_form(label, errors, element)

    flask.flash("Type updated successfully.")
    return flask.redirect(flask.url_for("types"), code=303)


@admin_required
def delete_type(id):
    element = db.get_or_404(ReportType, id)

    if element.reports:
        flask.flash(f"Type \"{element.label}\" is still used by "
                    f"{len(element.reports)} report(s): it cannot be deleted.", "error")
        return flask.redirect(flask.url_for("types"), code=303)

    db.session.delete(element)
    db.session.commit()
    flask.flash("Type deleted successfully.")
    return flask.redirect(flask.url_for("types"), code=303)


@login_required
def api_reports():
    elements = db.session.scalars(allowed_reports().order_by(Report.id))
    return flask.jsonify(reports=[{"id": r.id, "title": r.title} for r in elements])


@login_required
def map():
    return flask.render_template("map.html", location=ISEN_LOCATION)


def forbidden(error):
    return flask.render_template("403.html"), 403


def not_found(error):
    return flask.render_template("404.html"), 404


def register_routes(app):
    app.add_url_rule("/", "home", home)
    app.add_url_rule("/reports", "reports", reports)
    app.add_url_rule("/reports/<int:id>", "report", report)
    app.add_url_rule("/reports/new", "new_report", new_report, methods=["GET", "POST"])
    app.add_url_rule("/reports/<int:id>/edit", "edit_report", edit_report, methods=["GET", "POST"])
    app.add_url_rule("/reports/<int:id>/delete", "delete_report", delete_report, methods=["POST"])
    app.add_url_rule("/types", "types", types)
    app.add_url_rule("/types/new", "new_type", new_type, methods=["GET", "POST"])
    app.add_url_rule("/types/<int:id>/edit", "edit_type", edit_type, methods=["GET", "POST"])
    app.add_url_rule("/types/<int:id>/delete", "delete_type", delete_type, methods=["POST"])
    app.add_url_rule("/api/reports", "api_reports", api_reports)
    app.add_url_rule("/map", "map", map)
    app.register_error_handler(403, forbidden)
    app.register_error_handler(404, not_found)
