"""Calculs sur les dépenses avec Pandas."""

from __future__ import annotations

import pandas as pd

from storage import Expense

COLUMNS = ["date", "category", "description", "amount"]


def to_dataframe(expenses: list[Expense]) -> pd.DataFrame:
    if not expenses:
        return pd.DataFrame(columns=COLUMNS)
    df = pd.DataFrame([e.to_dict() for e in expenses])[COLUMNS]
    df["amount"] = df["amount"].astype(float)
    return df.sort_values("date")


def summarize(expenses: list[Expense], budget: float | None) -> dict:
    df = to_dataframe(expenses)
    total = round(float(df["amount"].sum()), 2) if not df.empty else 0.0

    by_category = (
        df.groupby("category")["amount"].sum().round(2)
        .sort_values(ascending=False).to_dict()
        if not df.empty else {}
    )
    by_day = (
        df.groupby("date")["amount"].sum().cumsum().round(2).to_dict()
        if not df.empty else {}
    )

    remaining = round(budget - total, 2) if budget is not None else None
    used_pct = round(total / budget * 100, 1) if budget else None

    return {
        "total": total,
        "count": int(len(df)),
        "budget": budget,
        "remaining": remaining,
        "used_pct": used_pct,
        "over_budget": budget is not None and total > budget,
        "by_category": by_category,
        "cumulative_by_day": by_day,
    }


def to_csv(expenses: list[Expense]) -> str:
    df = to_dataframe(expenses)
    return df.to_csv(index=False, sep=";", decimal=",")
