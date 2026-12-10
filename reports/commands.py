import click
from sqlalchemy import select
from werkzeug.security import generate_password_hash

from .extensions import db
from .models import ROLES, Client, User


@click.command("create-client", help="Create a client named NAME.")
@click.argument("name")
def create_client(name):
    db.session.add(Client(name=name.strip()))
    db.session.commit()
    click.echo(f"Client created: {name}")


@click.command("create-user", help="Create an account with a hashed password.")
@click.option("--name", prompt=True, help="Display name.")
@click.option("--email", prompt=True, help="Login email (unique).")
@click.option("--role", type=click.Choice(ROLES), default="member", show_default=True)
@click.option("--client", "client_name", default="", help="Client name (required for a member).")
@click.password_option()
def create_user(name, email, role, client_name, password):
    client = None
    if client_name:
        client = db.session.scalar(select(Client).where(Client.name == client_name))
        if client is None:
            raise click.ClickException(f"Unknown client: {client_name}")
    if role == "member" and client is None:
        raise click.ClickException("A member must belong to a client (--client).")

    user = User(
        name=name.strip(),
        email=email.strip().lower(),
        password_hash=generate_password_hash(password),
        role=role,
        client=client,
    )
    db.session.add(user)
    db.session.commit()
    click.echo(f"User created: {user.email} ({role}, client: {client or 'none'})")


def register_commands(app):
    app.cli.add_command(create_client)
    app.cli.add_command(create_user)
