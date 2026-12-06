"""StudentBudget Cloud — application Flask."""

from __future__ import annotations

import os
from datetime import date

from flask import (Flask, Response, flash, jsonify, redirect,
                   render_template, request, url_for)

from analytics import summarize, to_csv
from storage import CATEGORIES, repository_from_env, seed_demo, validate_expense


def _setup_monitoring() -> None:
    """Active Application Insights."""
    if not os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING"):
        return

    from azure.monitor.opentelemetry import configure_azure_monitor

    configure_azure_monitor(
        instrumentation_options={
            "flask": {"enabled": False}
        }
    )

    print("Application Insights configured", flush=True)


def _valid_month(value: str | None) -> str:
    try:
        return date.fromisoformat(f"{value}-01").strftime("%Y-%m")
    except (TypeError, ValueError):
        return date.today().strftime("%Y-%m")


def create_app(repo=None) -> Flask:
    _setup_monitoring()

    app = Flask(__name__)
    if os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING"):
        from opentelemetry.instrumentation.flask import FlaskInstrumentor

        FlaskInstrumentor().instrument_app(app)
        print("Flask instrumentation enabled", flush=True)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or os.urandom(24)
    app.repo = repo if repo is not None else repository_from_env()

    if os.environ.get("SEED_DEMO") == "1":
        seed_demo(app.repo, date.today().strftime("%Y-%m"))

    @app.get("/")
    def index():
        month = _valid_month(request.args.get("month"))
        expenses = app.repo.list_expenses(month)
        stats = summarize(expenses, app.repo.get_budget(month))
        return render_template("index.html", month=month, stats=stats,
                               expenses=expenses, categories=CATEGORIES,
                               today=date.today().isoformat())

    @app.post("/expenses")
    def add_expense():
        try:
            expense = validate_expense(request.form.get("date"),
                                       request.form.get("amount"),
                                       request.form.get("category"),
                                       request.form.get("description", ""))
        except ValueError as err:
            flash(str(err), "error")
            return redirect(url_for("index", month=request.form.get("month")))
        app.repo.add_expense(expense)
        flash("Dépense ajoutée.", "success")
        return redirect(url_for("index", month=expense.month))

    @app.post("/expenses/<month>/<expense_id>/delete")
    def delete_expense(month, expense_id):
        app.repo.delete_expense(_valid_month(month), expense_id)
        flash("Dépense supprimée.", "success")
        return redirect(url_for("index", month=month))

    @app.post("/budget")
    def set_budget():
        month = _valid_month(request.form.get("month"))
        try:
            amount = round(float(request.form.get("amount", "")
                                 .replace(",", ".")), 2)
            if amount <= 0:
                raise ValueError
        except ValueError:
            flash("Budget invalide.", "error")
            return redirect(url_for("index", month=month))
        app.repo.set_budget(month, amount)
        flash("Budget enregistré.", "success")
        return redirect(url_for("index", month=month))

    @app.get("/history")
    def history():
        expenses = app.repo.list_expenses()
        months: dict[str, float] = {}
        for e in expenses:
            months[e.month] = round(months.get(e.month, 0) + e.amount, 2)
        rows = [{"month": m, "total": t,
                 "budget": app.repo.get_budget(m)}
                for m, t in sorted(months.items(), reverse=True)]
        return render_template("history.html", rows=rows)

    @app.get("/report.csv")
    def report():
        month = _valid_month(request.args.get("month"))
        csv_data = to_csv(app.repo.list_expenses(month))
        return Response(
            "﻿" + csv_data,  # BOM pour un affichage correct dans Excel
            mimetype="text/csv",
            headers={"Content-Disposition":
                     f"attachment; filename=studentbudget-{month}.csv"},
        )

    @app.get("/api/summary")
    def api_summary():
        month = _valid_month(request.args.get("month"))
        stats = summarize(app.repo.list_expenses(month),
                          app.repo.get_budget(month))
        return jsonify(month=month, **stats)

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    return app


# Point d'entrée Gunicorn : gunicorn app:app
app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)),
            debug=True)
