"""Couche de stockage de StudentBudget.

Deux implémentations partagent la même interface :
- MemoryRepository : en mémoire, pour le développement local et les tests ;
- TableRepository : Azure Table Storage, authentification Entra ID
  (identité managée en production via DefaultAzureCredential).
"""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass, asdict
from datetime import date

CATEGORIES = [
    "Logement",
    "Alimentation",
    "Transport",
    "Loisirs",
    "Études",
    "Santé",
    "Autre",
]


@dataclass
class Expense:
    id: str
    date: str          # AAAA-MM-JJ
    amount: float
    category: str
    description: str = ""

    @property
    def month(self) -> str:
        return self.date[:7]

    def to_dict(self) -> dict:
        return asdict(self)


def validate_expense(raw_date: str, raw_amount: str, category: str,
                     description: str = "") -> Expense:
    """Valide les champs d'un formulaire et renvoie une Expense.

    Lève ValueError avec un message lisible si une valeur est invalide.
    """
    try:
        parsed = date.fromisoformat(raw_date)
    except (TypeError, ValueError):
        raise ValueError("Date invalide (format attendu AAAA-MM-JJ).")
    try:
        amount = round(float(str(raw_amount).replace(",", ".")), 2)
    except (TypeError, ValueError):
        raise ValueError("Montant invalide.")
    if amount <= 0:
        raise ValueError("Le montant doit être positif.")
    if category not in CATEGORIES:
        raise ValueError("Catégorie inconnue.")
    return Expense(
        id=uuid.uuid4().hex,
        date=parsed.isoformat(),
        amount=amount,
        category=category,
        description=(description or "").strip()[:200],
    )


class MemoryRepository:
    def __init__(self):
        self._expenses: dict[str, Expense] = {}
        self._budgets: dict[str, float] = {}

    def add_expense(self, expense: Expense) -> None:
        self._expenses[expense.id] = expense

    def delete_expense(self, month: str, expense_id: str) -> None:
        self._expenses.pop(expense_id, None)

    def list_expenses(self, month: str | None = None) -> list[Expense]:
        items = [e for e in self._expenses.values()
                 if month is None or e.month == month]
        return sorted(items, key=lambda e: e.date, reverse=True)

    def set_budget(self, month: str, amount: float) -> None:
        self._budgets[month] = amount

    def get_budget(self, month: str) -> float | None:
        return self._budgets.get(month)


class TableRepository:
    """Azure Table Storage.

    Table expenses : PartitionKey = mois (AAAA-MM), RowKey = id.
    Table budgets  : PartitionKey = "budget", RowKey = mois.
    """

    def __init__(self, account_name: str,
                 expenses_table: str = "expenses",
                 budgets_table: str = "budgets"):
        from azure.data.tables import TableServiceClient
        from azure.identity import DefaultAzureCredential

        endpoint = f"https://{account_name}.table.core.windows.net"
        service = TableServiceClient(endpoint=endpoint,
                                     credential=DefaultAzureCredential())
        self._expenses = service.create_table_if_not_exists(expenses_table)
        self._budgets = service.create_table_if_not_exists(budgets_table)

    def add_expense(self, expense: Expense) -> None:
        self._expenses.upsert_entity({
            "PartitionKey": expense.month,
            "RowKey": expense.id,
            "date": expense.date,
            "amount": expense.amount,
            "category": expense.category,
            "description": expense.description,
        })

    def delete_expense(self, month: str, expense_id: str) -> None:
        self._expenses.delete_entity(partition_key=month, row_key=expense_id)

    def list_expenses(self, month: str | None = None) -> list[Expense]:
        if month:
            entities = self._expenses.query_entities(
                "PartitionKey eq @m", parameters={"m": month})
        else:
            entities = self._expenses.list_entities()
        items = [Expense(id=e["RowKey"], date=e["date"],
                         amount=float(e["amount"]), category=e["category"],
                         description=e.get("description", ""))
                 for e in entities]
        return sorted(items, key=lambda e: e.date, reverse=True)

    def set_budget(self, month: str, amount: float) -> None:
        self._budgets.upsert_entity({
            "PartitionKey": "budget", "RowKey": month, "amount": amount})

    def get_budget(self, month: str) -> float | None:
        from azure.core.exceptions import ResourceNotFoundError
        try:
            entity = self._budgets.get_entity("budget", month)
        except ResourceNotFoundError:
            return None
        return float(entity["amount"])


def repository_from_env():
    """Table Storage si STORAGE_ACCOUNT_NAME est défini, sinon mémoire."""
    account = os.environ.get("STORAGE_ACCOUNT_NAME")
    if account:
        return TableRepository(account)
    return MemoryRepository()


def seed_demo(repo, month: str) -> None:
    """Ajoute des données fictives pour la démonstration."""
    demo = [
        ("05", 450.0, "Logement", "Loyer (fictif)"),
        ("06", 32.5, "Alimentation", "Courses"),
        ("08", 25.0, "Transport", "Pass Ilévia"),
        ("12", 14.9, "Loisirs", "Cinéma"),
        ("15", 48.2, "Alimentation", "Courses"),
        ("18", 19.0, "Études", "Livre de cours"),
        ("22", 9.5, "Santé", "Pharmacie"),
    ]
    for day, amount, category, desc in demo:
        repo.add_expense(validate_expense(f"{month}-{day}", str(amount),
                                          category, desc))
    if repo.get_budget(month) is None:
        repo.set_budget(month, 800.0)
