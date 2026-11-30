import hmac
import json
import os
import secrets
from datetime import datetime, timezone
from functools import wraps

from flask import (Flask, abort, flash, redirect, render_template, request,
                   session, url_for)
from sqlalchemy import (DateTime, Integer, String, Text, create_engine, delete,
                        select)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from werkzeug.middleware.proxy_fix import ProxyFix

from solver import solve_secret_santa

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)
app.secret_key = os.environ["FLASK_SECRET_KEY"]
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]


def get_database_url() -> str:
    url = os.environ["DATABASE_URL"]
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


engine = create_engine(get_database_url(), pool_pre_ping=True)


class Base(DeclarativeBase):
    pass


class Participant(Base):
    __tablename__ = "participants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    exclusions_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    @property
    def exclusions(self) -> list[str]:
        return json.loads(self.exclusions_json)


class Assignment(Base):
    __tablename__ = "assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    year: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    santa_name: Mapped[str] = mapped_column(String(120), nullable=False)
    target_name: Mapped[str] = mapped_column(String(120), nullable=False)
    token: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    opened_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    open_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


# Auto-create tables in Neon on startup
Base.metadata.create_all(engine)


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)

    return wrapper


@app.route("/")
def index():
    return redirect(url_for("admin"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        submitted = request.form.get("password", "")
        if hmac.compare_digest(submitted, ADMIN_PASSWORD):
            session["is_admin"] = True
            return redirect(url_for("admin"))
        flash("Invalid password.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/admin", methods=["GET"])
@admin_required
def admin():
    current_year = datetime.now(timezone.utc).year
    selected_year = request.args.get("year", default=current_year, type=int)

    with Session(engine) as db:
        participants = db.scalars(select(Participant).order_by(Participant.name)).all()
        participants_data = [
            {"name": p.name, "exclusions": p.exclusions} for p in participants
        ]

        # Blind query: intentionally omit Assignment.target_name
        rows = db.execute(
            select(
                Assignment.santa_name,
                Assignment.token,
                Assignment.opened_at,
                Assignment.open_count,
            )
            .where(Assignment.year == selected_year)
            .order_by(Assignment.santa_name)
        ).all()

    links = [
        {
            "santa": row.santa_name,
            "url": url_for("reveal", token=row.token, _external=True),
            "opened_at": (
                row.opened_at.strftime("%Y-%m-%d %H:%M UTC") if row.opened_at else None
            ),
            "open_count": row.open_count,
        }
        for row in rows
    ]

    return render_template(
        "admin.html",
        participants_data=participants_data,
        links=links,
        selected_year=selected_year,
    )


@app.route("/admin/save", methods=["POST"])
@admin_required
def save_participants():
    selected_year = request.form.get(
        "year", default=datetime.now(timezone.utc).year, type=int
    )
    raw_json = request.form.get("participants_json", "[]")

    try:
        items = json.loads(raw_json)
        cleaned: list[tuple[str, list[str]]] = []
        seen_names: set[str] = set()

        for item in items:
            name = item.get("name", "").strip()
            if not name:
                continue
            if name in seen_names:
                raise ValueError(f"Duplicate participant name: {name}")
            seen_names.add(name)
            exclusions = sorted(
                {
                    e.strip()
                    for e in item.get("exclusions", [])
                    if e.strip() and e.strip() != name
                }
            )
            cleaned.append((name, exclusions))

        # Keep only exclusions pointing to valid saved participants
        cleaned = [(name, [e for e in ex if e in seen_names]) for name, ex in cleaned]

        with Session(engine) as db:
            db.execute(delete(Participant))
            for name, exclusions in cleaned:
                db.add(Participant(name=name, exclusions_json=json.dumps(exclusions)))
            db.commit()

        flash("Participant list and exclusions saved.", "success")
    except (json.JSONDecodeError, ValueError) as exc:
        flash(str(exc), "error")

    return redirect(url_for("admin", year=selected_year))


@app.route("/admin/draw", methods=["POST"])
@admin_required
def run_draw():
    selected_year = request.form.get(
        "year", default=datetime.now(timezone.utc).year, type=int
    )
    exclude_last_year = request.form.get("exclude_last_year") == "1"

    with Session(engine) as db:
        participants = db.scalars(select(Participant).order_by(Participant.name)).all()
        if len(participants) < 2:
            flash("Save at least 2 participants before running a draw.", "error")
            return redirect(url_for("admin", year=selected_year))

        exclusions: dict[str, set[str]] = {
            p.name: set(p.exclusions) for p in participants
        }

        if exclude_last_year:
            prev_rows = db.execute(
                select(Assignment.santa_name, Assignment.target_name).where(
                    Assignment.year == selected_year - 1
                )
            ).all()
            for santa, prev_target in prev_rows:
                if santa in exclusions and prev_target in exclusions:
                    exclusions[santa].add(prev_target)

        try:
            pairings = solve_secret_santa(exclusions)
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("admin", year=selected_year))

        db.execute(delete(Assignment).where(Assignment.year == selected_year))
        for santa, target in pairings.items():
            db.add(
                Assignment(
                    year=selected_year,
                    santa_name=santa,
                    target_name=target,
                    token=secrets.token_urlsafe(24),
                )
            )
        db.commit()

    flash(f"New Secret Santa draw generated for {selected_year}!", "success")
    return redirect(url_for("admin", year=selected_year))


@app.route("/wichtel/<token>")
def reveal(token: str):
    with Session(engine) as db:
        assignment = db.scalar(select(Assignment).where(Assignment.token == token))
        if assignment is None:
            abort(404)

        if assignment.opened_at is None:
            assignment.opened_at = datetime.now(timezone.utc)
        assignment.open_count += 1
        santa = assignment.santa_name
        target = assignment.target_name
        year = assignment.year
        db.commit()

    return render_template("reveal.html", santa=santa, target=target, year=year)
