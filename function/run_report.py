import logging
import os

from function_app import generate_report, _previous_month

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    month = os.environ.get("REPORT_MONTH") or _previous_month()

    logging.info("Generation du rapport pour %s", month)
    blob_name = generate_report(month)
    logging.info("Rapport disponible : %s", blob_name)

 