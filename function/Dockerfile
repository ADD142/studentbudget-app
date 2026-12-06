FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY function_app.py .
COPY run_report.py .

RUN useradd --create-home appuser
USER appuser

CMD ["python", "run_report.py"]