import pytest

from analytics import summarize, to_csv
from storage import validate_expense


def test_validate_expense_ok():
    e = validate_expense("2026-12-03", "12,50", "Alimentation", " Courses ")
    assert e.amount == 12.5
    assert e.month == "2026-12"
    assert e.description == "Courses"


@pytest.mark.parametrize("date_, amount, category", [
    ("pas-une-date", "10", "Alimentation"),
    ("2026-12-03", "abc", "Alimentation"),
    ("2026-12-03", "-5", "Alimentation"),
    ("2026-12-03", "10", "Catégorie inconnue"),
])
def test_validate_expense_invalid(date_, amount, category):
    with pytest.raises(ValueError):
        validate_expense(date_, amount, category)


def test_repository_filters_by_month(repo):
    repo.add_expense(validate_expense("2026-11-30", "10", "Autre"))
    repo.add_expense(validate_expense("2026-12-01", "20", "Autre"))
    assert len(repo.list_expenses("2026-12")) == 1
    assert len(repo.list_expenses()) == 2


def test_summarize_with_budget():
    expenses = [
        validate_expense("2026-12-01", "100", "Logement"),
        validate_expense("2026-12-02", "50", "Alimentation"),
        validate_expense("2026-12-02", "25", "Alimentation"),
    ]
    s = summarize(expenses, 150.0)
    assert s["total"] == 175.0
    assert s["over_budget"] is True
    assert s["remaining"] == -25.0
    assert s["by_category"] == {"Logement": 100.0, "Alimentation": 75.0}
    assert s["cumulative_by_day"] == {"2026-12-01": 100.0, "2026-12-02": 175.0}


def test_summarize_empty():
    s = summarize([], None)
    assert s["total"] == 0.0
    assert s["remaining"] is None
    assert s["by_category"] == {}


def test_to_csv():
    csv_text = to_csv([validate_expense("2026-12-01", "12.5", "Loisirs", "Ciné")])
    lines = csv_text.strip().splitlines()
    assert lines[0] == "date;category;description;amount"
    assert lines[1] == "2026-12-01;Loisirs;Ciné;12,5"
