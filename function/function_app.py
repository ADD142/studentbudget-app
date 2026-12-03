"""Azure Functions — génération des rapports CSV mensuels.

- Déclencheur Timer : le 1er de chaque mois à 06:00 UTC, rapport du mois précédent.
- Déclencheur HTTP  : GET /api/report?month=AAAA-MM pour générer un rapport à la demande.

Les dépenses sont lues dans Azure Table Storage et le rapport est écrit
dans le conteneur Blob "reports". L'authentification passe par l'identité
managée de la Function (DefaultAzureCredential + AZURE_CLIENT_ID).
"""

from __future__ import annotations

import csv
import io
import logging
import os
from datetime import date, timedelta

import azure.functions as func
from azure.data.tables import TableServiceClient
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient, ContentSettings

app = func.FunctionApp()

ACCOUNT = os.environ.get("STORAGE_ACCOUNT_NAME", "")
REPORTS_CONTAINER = os.environ.get("REPORTS_CONTAINER", "reports")


def _previous_month(today: date | None = None) -> str:
    first = (today or date.today()).replace(day=1)
    return (first - timedelta(days=1)).strftime("%Y-%m")


def _valid_month(value: str | None) -> str | None:
    try:
        return date.fromisoformat(f"{value}-01").strftime("%Y-%m")
    except (TypeError, ValueError):
        return None


def build_csv(rows: list[dict]) -> str:
    """Construit le CSV (séparateur ;) avec une ligne de total."""
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";")
    writer.writerow(["date", "category", "description", "amount"])
    total = 0.0
    for r in sorted(rows, key=lambda r: r["date"]):
        amount = float(r["amount"])
        total += amount
        writer.writerow([r["date"], r["category"], r.get("description", ""),
                         f"{amount:.2f}".replace(".", ",")])
    writer.writerow(["TOTAL", "", "", f"{total:.2f}".replace(".", ",")])
    return out.getvalue()


def generate_report(month: str) -> str:
    credential = DefaultAzureCredential()
    tables = TableServiceClient(
        endpoint=f"https://{ACCOUNT}.table.core.windows.net",
        credential=credential)
    expenses = tables.get_table_client("expenses")
    rows = list(expenses.query_entities("PartitionKey eq @m",
                                        parameters={"m": month}))

    blobs = BlobServiceClient(
        account_url=f"https://{ACCOUNT}.blob.core.windows.net",
        credential=credential)
    container = blobs.get_container_client(REPORTS_CONTAINER)
    if not container.exists():
        container.create_container()

    blob_name = f"studentbudget-{month}.csv"
    container.upload_blob(
        blob_name, "﻿" + build_csv(rows), overwrite=True,
        content_settings=ContentSettings(content_type="text/csv"))
    logging.info("Rapport %s généré (%d dépenses)", blob_name, len(rows))
    return blob_name


@app.timer_trigger(schedule="0 0 6 1 * *", arg_name="timer",
                   run_on_startup=False)
def monthly_report(timer: func.TimerRequest) -> None:
    generate_report(_previous_month())


@app.route(route="report", methods=["GET"],
           auth_level=func.AuthLevel.FUNCTION)
def report_on_demand(req: func.HttpRequest) -> func.HttpResponse:
    month = _valid_month(req.params.get("month")) or _previous_month()
    blob_name = generate_report(month)
    return func.HttpResponse(f"Rapport généré : {REPORTS_CONTAINER}/{blob_name}",
                             status_code=200)
