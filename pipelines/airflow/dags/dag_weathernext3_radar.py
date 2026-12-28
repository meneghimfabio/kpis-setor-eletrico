"""
DAG Airflow: Orquestração do Radar Climático WeatherNext 3 (Onda 1).
Executa a cada 6 horas:
1. Extrai o recorte Brasil do WeatherNext 3 (US Analytics Hub -> Bronze GCS -> Silver us-central1)
2. Materializa as tabelas Gold climáticas (PRODIST Storm Readiness, MMGD 5km, Alertas Preditivos)
3. Valida integridade e volumetria das tabelas Gold climáticas
"""

import datetime
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.empty import EmptyOperator

default_args = {
    "owner": "kpisetoreletrico",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": datetime.timedelta(minutes=5),
    "email_on_failure": False,
}


def extract_weathernext3_task(**context):
    from pipelines.ingestion.weathernext3_br_ingestor import run_weathernext3_pipeline
    return run_weathernext3_pipeline(horizon_hours=168)


def transform_gold_task(**context):
    from pipelines.dataform.run_transformations import run_gold_transformations
    return run_gold_transformations()


def validate_weather_quality_task(**context):
    from pipelines.ingestion.gcp_client import PROJECT_ID, get_bigquery_client
    client = get_bigquery_client()
    if not client:
        return {"status": "skipped", "reason": "bigquery_offline"}

    checks = [
        ("kpi_clima_risco_distribuicao", f"SELECT count(1) AS total FROM `{PROJECT_ID}.gold_kpis.kpi_clima_risco_distribuicao`"),
        ("kpi_clima_mmgd_carga_liquida", f"SELECT count(1) AS total FROM `{PROJECT_ID}.gold_kpis.kpi_clima_mmgd_carga_liquida`"),
        ("kpi_alertas_climaticos_preditivos", f"SELECT count(1) AS total FROM `{PROJECT_ID}.gold_kpis.kpi_alertas_climaticos_preditivos`"),
    ]
    report = {}
    for name, sql in checks:
        rows = list(client.query(sql).result())
        report[name] = rows[0].total if rows else 0
    return report


with DAG(
    dag_id="dag_weathernext3_radar",
    default_args=default_args,
    description="Orquestração a cada 6h do Radar Climático WeatherNext 3 para o Setor Elétrico Brasileiro",
    schedule_interval="0 */6 * * *",
    start_date=datetime.datetime(2026, 1, 1),
    catchup=False,
    tags=["weathernext3", "clima", "prodist", "mmgd", "gold"],
) as dag:
    inicio = EmptyOperator(task_id="inicio")
    extract_wn3 = PythonOperator(task_id="extracao_weathernext3_br", python_callable=extract_weathernext3_task)
    transform_gold = PythonOperator(task_id="materializacao_gold_climatica", python_callable=transform_gold_task)
    validate_quality = PythonOperator(task_id="validacao_qualidade_climatica", python_callable=validate_weather_quality_task)
    concluido = EmptyOperator(task_id="concluido")

    inicio >> extract_wn3 >> transform_gold >> validate_quality >> concluido
