import os
import io
import re
import logging
import subprocess
from typing import Optional
from google.cloud import bigquery
from google.oauth2 import credentials

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("datalake_gcp_client")

PROJECT_ID = os.getenv("GCP_PROJECT_ID", "kpisetoreletrico")
BRONZE_BUCKET = os.getenv("GCS_BRONZE_BUCKET", "kpisetoreletrico-datalake-bronze")
LOCATION = os.getenv("BQ_LOCATION", "us-central1")

WEATHERNEXT_SILVER_DATASET = os.getenv("WEATHERNEXT_SILVER_DATASET", "weathernext_silver")
WEATHERNEXT3_SOURCE_DATASET = os.getenv("WEATHERNEXT3_SOURCE_DATASET", "kpisetoreletrico.weathernext_3").strip()
WEATHERNEXT3_MAX_BYTES_BILLED = int(os.getenv("WEATHERNEXT3_MAX_BYTES_BILLED", "2500000000000"))
WEATHERNEXT3_HORIZON_HOURS = int(os.getenv("WEATHERNEXT3_HORIZON_HOURS", "168"))

_BQ_DATASET_REF_PATTERN = re.compile(r"^[A-Za-z0-9_-]+(\.[A-Za-z0-9_]+){1,2}$")


def validate_bq_dataset_ref(ref: str) -> str:
    """Valida referência de dataset/tabela BigQuery contra allow-list estrita para evitar SQL Injection."""
    cleaned = str(ref or "").strip().strip("`")
    if not _BQ_DATASET_REF_PATTERN.match(cleaned):
        raise ValueError(f"Referência BigQuery inválida: '{ref}'.")
    return cleaned


def get_gcp_credentials():
    """Obtém ADC renovável primeiro e usa fallback via `gcloud auth print-access-token`."""
    try:
        import google.auth
        from google.auth.transport.requests import Request

        adc_creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        if not adc_creds.valid:
            adc_creds.refresh(Request())
        return adc_creds
    except Exception:
        pass

    try:
        token = subprocess.check_output(["gcloud", "auth", "print-access-token"], timeout=10).decode().strip().split()[-1]
        return credentials.Credentials(token)
    except Exception as e:
        logger.warning(f"Não foi possível obter token via gcloud: {e}. Usando credenciais padrão.")
        return None


def get_bigquery_client(location: Optional[str] = None) -> Optional[bigquery.Client]:
    """Cria cliente BigQuery resiliente; retorna None se credenciais estiverem ausentes em modo offline."""
    creds = get_gcp_credentials()
    try:
        if creds:
            return bigquery.Client(project=PROJECT_ID, credentials=creds, location=location)
        return bigquery.Client(project=PROJECT_ID, location=location)
    except Exception as e:
        logger.warning(f"BigQuery client indisponível ({e}). Operando em modo offline/contingência.")
        return None

def upload_to_bronze_gcs(data_bytes: bytes, destination_blob_name: str, content_type: str = "application/octet-stream") -> str:
    """Faz upload de arquivo bruto para a camada Bronze no GCS (nativo google-cloud-storage ou fallback gcloud)."""
    uri = f"gs://{BRONZE_BUCKET}/{destination_blob_name}"
    logger.info(f"Subindo {len(data_bytes)/1024/1024:.2f} MB para {uri}...")
    try:
        from google.cloud import storage
        client = storage.Client(project=PROJECT_ID)
        bucket = client.bucket(BRONZE_BUCKET)
        blob = bucket.blob(destination_blob_name)
        blob.upload_from_string(data_bytes, content_type=content_type)
        logger.info(f"Upload nativo GCS concluído com sucesso para: {uri}")
        return uri
    except Exception as e_storage:
        try:
            proc = subprocess.Popen(
                ["gcloud", "storage", "cp", "-", uri],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            stdout, stderr = proc.communicate(input=data_bytes)
            if proc.returncode != 0:
                logger.warning(f"Aviso no upload via gcloud storage (ambiente local/offline): {stderr.decode().strip()}")
                return uri
            logger.info(f"Upload concluído com sucesso para: {uri}")
            return uri
        except Exception as e:
            logger.warning(f"Falha de rede/GCS no upload para {uri} (modo fallback): {e}")
            return uri

def upload_file_to_bronze_gcs(local_file_path: str, destination_blob_name: str) -> str:
    """Faz upload de arquivo local diretamente para a camada Bronze no GCS (nativo google-cloud-storage ou fallback gcloud)."""
    uri = f"gs://{BRONZE_BUCKET}/{destination_blob_name}"
    file_size_mb = os.path.getsize(local_file_path) / 1024 / 1024
    logger.info(f"Subindo arquivo {local_file_path} ({file_size_mb:.2f} MB) para {uri}...")
    try:
        from google.cloud import storage
        client = storage.Client(project=PROJECT_ID)
        bucket = client.bucket(BRONZE_BUCKET)
        blob = bucket.blob(destination_blob_name)
        blob.upload_from_filename(local_file_path)
        logger.info(f"Upload nativo GCS concluído com sucesso para: {uri}")
        return uri
    except Exception as e_storage:
        try:
            res = subprocess.run(
                ["gcloud", "storage", "cp", local_file_path, uri],
                capture_output=True,
                text=True,
                check=True
            )
            logger.info(f"Upload concluído com sucesso para: {uri}")
            return uri
        except Exception as e:
            logger.warning(f"Aviso no upload via gcloud storage para {uri} (modo fallback): {e}")
            return uri

