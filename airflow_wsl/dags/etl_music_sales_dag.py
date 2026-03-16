from datetime import datetime, timedelta
import os
import sys
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator


# Rendre le module ETL importable par Airflow
PROJECT_ROOT = Path(__file__).resolve().parents[2]
ETL_PATH = PROJECT_ROOT / "etl"
if str(ETL_PATH) not in sys.path:
    sys.path.append(str(ETL_PATH))

from etl_data_vault import run_next_unprocessed_file  # type: ignore


def run_daily_etl():
    """
    Tâche Python appelée par Airflow.
    À chaque exécution, traite le PROCHAIN fichier CSV historique
    qui n'a pas encore été marqué comme traité.
    """
    run_next_unprocessed_file()


default_args = {
    "owner": "airflow",
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}


with DAG(
    dag_id="etl_music_sales",
    description="Pipeline ETL quotidien pour charger les ventes dans le Data Vault",
    default_args=default_args,
    schedule_interval="@daily",
    start_date=datetime(2009, 1, 1),
    catchup=False,
    tags=["music_sales", "data_vault", "dw"],
) as dag:

    run_etl = PythonOperator(
        task_id="run_etl_for_execution_date",
        python_callable=run_daily_etl,
    )

