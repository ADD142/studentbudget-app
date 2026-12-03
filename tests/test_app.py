def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json() == {"status": "ok"}


def test_index_empty(client):
    r = client.get("/?month=2026-12")
    assert r.status_code == 200
    assert "Aucune dépense" in r.get_data(as_text=True)


def test_add_expense_and_summary(client):
    r = client.post("/expenses", data={
        "date": "2026-12-03", "amount": "42.10",
        "category": "Alimentation", "description": "Courses"})
    assert r.status_code == 302

    client.post("/budget", data={"month": "2026-12", "amount": "100"})

    data = client.get("/api/summary?month=2026-12").get_json()
    assert data["total"] == 42.1
    assert data["budget"] == 100.0
    assert data["remaining"] == 57.9


def test_add_invalid_expense_is_rejected(client, repo):
    client.post("/expenses", data={
        "date": "2026-12-03", "amount": "-3", "category": "Alimentation"})
    assert repo.list_expenses() == []


def test_delete_expense(client, repo):
    client.post("/expenses", data={
        "date": "2026-12-03", "amount": "5", "category": "Autre"})
    expense = repo.list_expenses()[0]
    client.post(f"/expenses/{expense.month}/{expense.id}/delete")
    assert repo.list_expenses() == []


def test_csv_report(client):
    client.post("/expenses", data={
        "date": "2026-12-03", "amount": "5", "category": "Autre"})
    r = client.get("/report.csv?month=2026-12")
    assert r.status_code == 200
    assert r.mimetype == "text/csv"
    assert "studentbudget-2026-12.csv" in r.headers["Content-Disposition"]
    assert "2026-12-03;Autre" in r.get_data(as_text=True)


def test_history(client):
    client.post("/expenses", data={
        "date": "2026-11-10", "amount": "5", "category": "Autre"})
    r = client.get("/history")
    assert r.status_code == 200
    assert "2026-11" in r.get_data(as_text=True)


def test_invalid_month_falls_back(client):
    assert client.get("/?month=n'importe-quoi").status_code == 200
