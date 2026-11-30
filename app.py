import hmac
import json
import os
import secrets
from datetime import datetime, timezone
from functools import wraps

from flask import (Flask, abort, flash, jsonify, redirect, render_template,
                   request, session, url_for)
from sqlalchemy import (DateTime, Integer, String, Text, create_engine, delete,
                        inspect, select, text)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from werkzeug.middleware.proxy_fix import ProxyFix

from solver import analyze_secret_santa, solve_secret_santa

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)
app.secret_key = os.environ["FLASK_SECRET_KEY"]
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]
DEFAULT_MESSAGE_TEMPLATE = (
    "Moin {{name}}, hier ist dein Wichtel-Link für {{year}}: {{link}}"
)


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


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)


class YearConfig(Base):
    __tablename__ = "year_configs"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    config_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    @property
    def config(self) -> dict[str, list[str]]:
        return json.loads(self.config_json)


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


def init_db() -> None:
    Base.metadata.create_all(engine)
    inspector = inspect(engine)
    if "participants" in inspector.get_table_names():
        current_year = datetime.now(timezone.utc).year
        with Session(engine) as db:
            has_configs = db.scalar(select(YearConfig.year).limit(1))
            if has_configs is None:
                legacy_rows = db.execute(
                    text("SELECT name, exclusions_json FROM participants ORDER BY name")
                ).all()
                if legacy_rows:
                    migrated = {row[0]: json.loads(row[1]) for row in legacy_rows}
                    db.add(
                        YearConfig(year=current_year, config_json=json.dumps(migrated))
                    )
                    db.commit()


init_db()


def normalize_config(raw: object) -> dict[str, list[str]]:
    if not isinstance(raw, dict):
        raise ValueError(
            "Configuration must be a JSON object mapping names to exclusion lists."
        )

    cleaned_names: dict[str, list[str]] = {}
    for raw_name, raw_exclusions in raw.items():
        if not isinstance(raw_name, str) or not raw_name.strip():
            raise ValueError("All participant keys must be non-empty strings.")
        name = raw_name.strip()
        if name in cleaned_names:
            raise ValueError(f"Duplicate participant name: {name}")
        if not isinstance(raw_exclusions, list) or not all(
            isinstance(x, str) for x in raw_exclusions
        ):
            raise ValueError(f"Exclusions for '{name}' must be a list of strings.")
        cleaned_names[name] = [x.strip() for x in raw_exclusions if x.strip()]

    valid_people = set(cleaned_names.keys())
    normalized: dict[str, list[str]] = {}
    for name in sorted(valid_people):
        unknown = set(cleaned_names[name]) - valid_people
        if unknown:
            raise ValueError(
                f"Unknown person in exclusions for '{name}': {', '.join(sorted(unknown))}"
            )
        normalized[name] = sorted({x for x in cleaned_names[name] if x != name})

    return normalized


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
    is_past_year = selected_year < current_year

    with Session(engine) as db:
        config_years = set(db.scalars(select(YearConfig.year)).all())
        draw_years = set(db.scalars(select(Assignment.year).distinct()).all())
        available_years = sorted(
            config_years | draw_years | {current_year, selected_year}, reverse=True
        )

        msg_setting = db.get(AppSetting, "message_template")
        message_template = (
            msg_setting.value if msg_setting else DEFAULT_MESSAGE_TEMPLATE
        )

        year_cfg = db.get(YearConfig, selected_year)
        inherited_from: int | None = None

        if year_cfg is not None:
            config_map = year_cfg.config
        else:
            fallback = db.scalar(
                select(YearConfig)
                .where(YearConfig.year < selected_year)
                .order_by(YearConfig.year.desc())
                .limit(1)
            )
            if fallback is not None:
                config_map = fallback.config
                inherited_from = fallback.year
            else:
                config_map = {}

        prev_rows = db.execute(
            select(Assignment.santa_name, Assignment.target_name).where(
                Assignment.year == selected_year - 1
            )
        ).all()
        prev_year_pairs = {santa: target for santa, target in prev_rows}

        if is_past_year:
            rows = db.execute(
                select(
                    Assignment.santa_name,
                    Assignment.target_name,
                    Assignment.token,
                    Assignment.opened_at,
                    Assignment.open_count,
                )
                .where(Assignment.year == selected_year)
                .order_by(Assignment.santa_name)
            ).all()
            links = [
                {
                    "santa": r.santa_name,
                    "target": r.target_name,
                    "url": url_for("reveal", token=r.token, _external=True),
                    "opened_at": (
                        r.opened_at.strftime("%Y-%m-%d %H:%M UTC")
                        if r.opened_at
                        else None
                    ),
                    "open_count": r.open_count,
                }
                for r in rows
            ]
        else:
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
                    "santa": r.santa_name,
                    "target": None,
                    "url": url_for("reveal", token=r.token, _external=True),
                    "opened_at": (
                        r.opened_at.strftime("%Y-%m-%d %H:%M UTC")
                        if r.opened_at
                        else None
                    ),
                    "open_count": r.open_count,
                }
                for r in rows
            ]

    page_data = {
        "config": config_map,
        "prevYearPairs": prev_year_pairs,
        "selectedYear": selected_year,
        "messageTemplate": message_template,
        "sampleSanta": links[0]["santa"] if links else "Lukas",
        "sampleUrl": (
            links[0]["url"]
            if links
            else url_for("reveal", token="beispiel-token", _external=True)
        ),
    }

    return render_template(
        "admin.html",
        page_data=page_data,
        links=links,
        selected_year=selected_year,
        current_year=current_year,
        is_past_year=is_past_year,
        available_years=available_years,
        inherited_from=inherited_from,
    )


@app.route("/admin/analyze", methods=["POST"])
@admin_required
def analyze_config():
    payload = request.get_json(silent=True) or {}
    raw_config = payload.get("config", {})
    selected_year = int(payload.get("year", datetime.now(timezone.utc).year))
    exclude_last_year = bool(payload.get("exclude_last_year", False))

    try:
        normalized = normalize_config(raw_config)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    exclusions: dict[str, set[str]] = {
        santa: set(blocked) for santa, blocked in normalized.items()
    }

    if exclude_last_year:
        with Session(engine) as db:
            prev_rows = db.execute(
                select(Assignment.santa_name, Assignment.target_name).where(
                    Assignment.year == selected_year - 1
                )
            ).all()
            for santa, prev_target in prev_rows:
                if santa in exclusions and prev_target in exclusions:
                    exclusions[santa].add(prev_target)

    stats = analyze_secret_santa(exclusions)
    return jsonify(stats)


@app.route("/admin/save", methods=["POST"])
@admin_required
def save_config():
    selected_year = request.form.get(
        "year", default=datetime.now(timezone.utc).year, type=int
    )
    raw_json = request.form.get("config_json", "{}")

    try:
        parsed = json.loads(raw_json)
        normalized = normalize_config(parsed)

        with Session(engine) as db:
            existing = db.get(YearConfig, selected_year)
            serialized = json.dumps(normalized, ensure_ascii=False)
            if existing is None:
                db.add(YearConfig(year=selected_year, config_json=serialized))
            else:
                existing.config_json = serialized
            db.commit()

        flash(f"Configuration saved for {selected_year}.", "success")
    except (json.JSONDecodeError, ValueError) as exc:
        flash(f"Invalid configuration: {exc}", "error")

    return redirect(url_for("admin", year=selected_year))


@app.route("/admin/message", methods=["POST"])
@admin_required
def save_message_template():
    selected_year = request.form.get(
        "year", default=datetime.now(timezone.utc).year, type=int
    )
    template_text = request.form.get("message_template", "").strip()

    if not template_text:
        flash("Message template cannot be empty.", "error")
        return redirect(url_for("admin", year=selected_year))

    with Session(engine) as db:
        setting = db.get(AppSetting, "message_template")
        if setting is None:
            db.add(AppSetting(key="message_template", value=template_text))
        else:
            setting.value = template_text
        db.commit()

    flash("Message template saved.", "success")
    return redirect(url_for("admin", year=selected_year))


@app.route("/admin/draw", methods=["POST"])
@admin_required
def run_draw():
    selected_year = request.form.get(
        "year", default=datetime.now(timezone.utc).year, type=int
    )
    exclude_last_year = request.form.get("exclude_last_year") == "1"

    with Session(engine) as db:
        year_cfg = db.get(YearConfig, selected_year)
        if year_cfg is None or len(year_cfg.config) < 2:
            flash(
                f"Save a configuration with at least 2 participants for {selected_year} first.",
                "error",
            )
            return redirect(url_for("admin", year=selected_year))

        exclusions: dict[str, set[str]] = {
            santa: set(blocked) for santa, blocked in year_cfg.config.items()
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


@app.route("/wichtel/<token>", methods=["GET"])
def reveal(token: str):
    with Session(engine) as db:
        assignment = db.scalar(select(Assignment).where(Assignment.token == token))
        if assignment is None:
            abort(404)

        santa = assignment.santa_name
        year = assignment.year

    # Do NOT touch opened_at/open_count or pass target_name here—safe for link previews
    return render_template("reveal.html", santa=santa, year=year, token=token)


@app.route("/wichtel/<token>/open", methods=["POST"])
def open_reveal(token: str):
    with Session(engine) as db:
        assignment = db.scalar(select(Assignment).where(Assignment.token == token))
        if assignment is None:
            abort(404)

        if assignment.opened_at is None:
            assignment.opened_at = datetime.now(timezone.utc)
        assignment.open_count += 1
        target = assignment.target_name
        db.commit()

    return jsonify({"target": target})
