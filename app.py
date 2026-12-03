import os
from datetime import datetime

import flask
from flask_wtf.csrf import CSRFProtect

import validation
from data import ISEN_LOCATION

from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from sqlalchemy import CheckConstraint, DateTime, String, Text, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column

app = flask.Flask(__name__)
app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///reports.db"
db = SQLAlchemy(app)
migrate = Migrate(app, db)

csrf = CSRFProtect(app)

class Report(db.Model):
    __tablename__ = "report"
    __table_args__ = (
        CheckConstraint("length(title) BETWEEN 1 AND 80",
                        name="ck_report_title_length"),
        CheckConstraint("length(description) BETWEEN 10 AND 500",
                        name="ck_report_description_length"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="New")
    priority: Mapped[str | None] = mapped_column(String(20))
    follow_up_note: Mapped[str | None] = mapped_column(Text)

@app.route("/")
def home():
    return flask.render_template("index.html")


@app.route("/reports")
def reports():
    query = select(Report).order_by(Report.id)
    elements = db.session.scalars(query).all()
    return flask.render_template("list.html", reports=elements)


@app.route("/reports/<int:id>")
def report(id):
    element = db.get_or_404(Report, id)
    return flask.render_template("detail.html", report=element)


@app.route("/reports/new", methods=["GET", "POST"])
def new_report():
    values = {"title": "", "description": ""}
    errors = {}

    if flask.request.method == "POST":
        values["title"] = flask.request.form.get("title", "").strip()
        values["description"] = flask.request.form.get("description", "").strip()
        errors = validation.validate_report(values["title"], values["description"])

        if not errors:
            created = Report(title=values["title"], description=values["description"])
            try:
                db.session.add(created)
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                errors["form"] = "Unable to save this report with these values."
            else:
                flask.flash("Report created successfully.")
                return flask.redirect(flask.url_for("report", id=created.id), code=303)

    return flask.render_template(
        "new.html",
        values=values,
        errors=errors,
        limits=validation,
    ), 400 if errors else 200


@app.route("/map")
def map():
    return flask.render_template("map.html", location=ISEN_LOCATION)


@app.errorhandler(404)
def not_found(error):
    return flask.render_template("404.html"), 404
