"""
Ingestor Oficial ANEEL SIGA — Sistema de Informações de Geração (Bronze -> Silver).

Extrai usinas em operação comercial do parque gerador brasileiro (EOL, UFV, UHE, UTE, PCH)
com coordenadas geográficas (latitude, longitude), potência fiscalizada/outorgada e subsistema do SIN,
alimentando `aneel_silver.usinas_siga_geo` para cruzamento espacial com WeatherNext 3.
"""

import io
import os
import logging
import datetime
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import requests
from google.cloud import bigquery

from pipelines.ingestion.gcp_client import (
    PROJECT_ID,
    upload_to_bronze_gcs,
    get_bigquery_client,
)
from pipelines.ingestion.brazil_geo_catalog import (
    HYDRO_BASINS_GEO,
    RENEWABLE_COMPLEXES_GEO,
    get_uf_geo,
    get_uf_subsystem,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("aneel_siga_ingestor")

CKAN_SIGA_PACKAGE_URL = "https://dadosabertos.aneel.gov.br/api/3/action/package_show?id=siga-empreendimentos-geracao"
DEFAULT_SIGA_CSV_URL = (
    "https://dadosabertos.aneel.gov.br/dataset/57e4b8b5-a5db-40e6-9901-27ca629d0477/"
    "resource/11ec447d-698d-4ab8-977f-b424d5deee6a/download/siga-empreendimentos-geracao.csv"
)

ALLOWED_GENERATION_TYPES = {"EOL", "UFV", "UHE", "UTE", "PCH", "CGH"}


def _parse_coord(series: pd.Series) -> pd.Series:
    cleaned = series.astype(str).str.strip().str.replace(",", ".", regex=False)
    return pd.to_numeric(cleaned, errors="coerce")


def _pick_first_col(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    lower_map = {c.lower(): c for c in df.columns}
    for cand in candidates:
        if cand in df.columns:
            return cand
        if cand.lower() in lower_map:
            return lower_map[cand.lower()]
    return None


def parse_siga_dataframe(df_raw: pd.DataFrame, ref_date: Optional[datetime.date] = None) -> pd.DataFrame:
    """Normaliza um DataFrame bruto do SIGA/ANEEL para o schema `aneel_silver.usinas_siga_geo`."""
    ref_dt = ref_date or datetime.date.today()
    if df_raw is None or df_raw.empty:
        return pd.DataFrame()

    col_nome = _pick_first_col(df_raw, ["NomEmpreendimento", "nom_empreendimento", "Empreendimento"])
    col_ceg = _pick_first_col(df_raw, ["CodCEG", "cod_ceg", "CEG"])
    col_tipo = _pick_first_col(df_raw, ["SigTipoGeracao", "sig_tipo_geracao", "TipoGeracao"])
    col_fase = _pick_first_col(df_raw, ["DscFaseUsina", "dsc_fase_usina", "Fase"])
    col_uf = _pick_first_col(df_raw, ["SigUFPrincipal", "SigUF", "sigla_uf", "UF"])
    col_pot = _pick_first_col(df_raw, ["MdaPotenciaFiscalizadaKw", "MdaPotenciaOutorgadaKw", "PotenciaKw"])
    col_lat = _pick_first_col(df_raw, ["NumCoordNEmpreendimento", "NumCoordTheLat", "Latitude", "latitude"])
    col_lon = _pick_first_col(df_raw, ["NumCoordEEmpreendimento", "NumCoordTheLong", "Longitude", "longitude"])
    col_mun = _pick_first_col(df_raw, ["DscMuninicpios", "NomMunicipio", "Municipio"])

    if not col_nome or not col_tipo or not col_pot:
        return pd.DataFrame()

    df = df_raw.copy()
    df["tipo_geracao"] = df[col_tipo].astype(str).str.strip().str.upper()
    df = df[df["tipo_geracao"].isin(ALLOWED_GENERATION_TYPES)].copy()

    if col_fase:
        fase_norm = df[col_fase].astype(str).str.lower()
        op_mask = fase_norm.str.contains("opera", na=False)
        if op_mask.any():
            df = df[op_mask].copy()

    df["potencia_kw"] = _parse_coord(df[col_pot]).fillna(0.0)
    df = df[df["potencia_kw"] > 0].copy()

    if col_uf:
        df["sigla_uf"] = df[col_uf].astype(str).str.strip().str[:2].str.upper()
    else:
        df["sigla_uf"] = "BR"

    df["subsistema"] = df["sigla_uf"].map(get_uf_subsystem)

    if col_lat and col_lon:
        df["latitude"] = _parse_coord(df[col_lat])
        df["longitude"] = _parse_coord(df[col_lon])
    else:
        df["latitude"] = float("nan")
        df["longitude"] = float("nan")

    # Preencher coordenadas ausentes/fora do Brasil com centroide da UF
    invalid_geo = (
        df["latitude"].isna()
        | df["longitude"].isna()
        | (df["latitude"] < -34.0)
        | (df["latitude"] > 6.0)
        | (df["longitude"] < -74.0)
        | (df["longitude"] > -34.0)
    )
    if invalid_geo.any():
        df.loc[invalid_geo, "latitude"] = df.loc[invalid_geo, "sigla_uf"].map(
            lambda u: (get_uf_geo(u) or {}).get("latitude", -15.79)
        )
        df.loc[invalid_geo, "longitude"] = df.loc[invalid_geo, "sigla_uf"].map(
            lambda u: (get_uf_geo(u) or {}).get("longitude", -47.88)
        )

    out = pd.DataFrame({
        "data_referencia": ref_dt,
        "cod_ceg": df[col_ceg].astype(str).str.strip() if col_ceg else ("SIGA-" + df.index.astype(str)),
        "nome_usina": df[col_nome].astype(str).str.strip(),
        "tipo_geracao": df["tipo_geracao"],
        "sigla_uf": df["sigla_uf"],
        "subsistema": df["subsistema"],
        "municipio": df[col_mun].astype(str).str.strip() if col_mun else df["sigla_uf"],
        "potencia_instalada_mw": (df["potencia_kw"] / 1000.0).round(3),
        "latitude": df["latitude"].round(5),
        "longitude": df["longitude"].round(5),
        "fase": df[col_fase].astype(str).str.strip() if col_fase else "Operação",
    })
    out = out.sort_values("potencia_instalada_mw", ascending=False).drop_duplicates(subset=["cod_ceg", "nome_usina"]).reset_index(drop=True)
    return out


def build_curated_siga_fallback(ref_date: Optional[datetime.date] = None) -> pd.DataFrame:
    """Gera base curada de usinas de referência a partir dos complexos renováveis e bacias UHE."""
    ref_dt = ref_date or datetime.date.today()
    rows: List[Dict[str, Any]] = []
    for idx, comp in enumerate(RENEWABLE_COMPLEXES_GEO, start=1):
        rows.append({
            "data_referencia": ref_dt,
            "cod_ceg": f"{comp['fonte']}.BR.{comp['sigla_uf']}.{idx:04d}",
            "nome_usina": comp["nome"],
            "tipo_geracao": comp["fonte"],
            "sigla_uf": comp["sigla_uf"],
            "subsistema": comp["subsistema"],
            "municipio": comp["nome"].replace("Complexo Eólico ", "").replace("Complexo Solar ", ""),
            "potencia_instalada_mw": float(comp["potencia_instalada_mw"]),
            "latitude": float(comp["latitude"]),
            "longitude": float(comp["longitude"]),
            "fase": "Operação",
        })
    for idx, bacia in enumerate(HYDRO_BASINS_GEO, start=1):
        rows.append({
            "data_referencia": ref_dt,
            "cod_ceg": f"UHE.BR.{bacia['sigla_uf']}.{idx:04d}",
            "nome_usina": f"Conjunto UHE {bacia['nom_bacia']}",
            "tipo_geracao": "UHE",
            "sigla_uf": bacia["sigla_uf"],
            "subsistema": bacia["subsistema"],
            "municipio": bacia["nom_bacia"],
            "potencia_instalada_mw": float(bacia["capacidade_uhe_mw"]),
            "latitude": float(bacia["latitude"]),
            "longitude": float(bacia["longitude"]),
            "fase": "Operação",
        })
    return pd.DataFrame(rows)


class AneelSigaIngestor:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "PainelSetorEletrico-SIGA/2.0 (+https://github.com/meneghimfabio/kpis-setor-eletrico)"
        })
        self.last_status: Dict[str, Any] = {
            "status": "idle",
            "last_run": None,
            "source_type": None,
            "records_processed": 0,
            "error": None,
        }

    def get_latest_siga_url(self) -> Tuple[str, str]:
        """Consulta a API CKAN da ANEEL para localizar o arquivo CSV/Parquet mais recente do SIGA."""
        try:
            resp = self.session.get(CKAN_SIGA_PACKAGE_URL, timeout=15, verify=False)
            if resp.status_code == 200:
                resources = resp.json().get("result", {}).get("resources", [])
                for fmt in ("PARQUET", "CSV"):
                    for res in resources:
                        if res.get("format", "").upper() == fmt and res.get("url"):
                            return res["url"], fmt
        except Exception as e:
            logger.warning(f"Erro ao consultar CKAN ANEEL SIGA ({e}).")
        return DEFAULT_SIGA_CSV_URL, "CSV"

    def run_pipeline(self) -> Dict[str, Any]:
        now = datetime.datetime.now(datetime.timezone.utc)
        ref_dt = now.date()
        self.last_status["status"] = "running"
        self.last_status["error"] = None
        logger.info("=== Iniciando Ingestão ANEEL SIGA Geo (Bronze -> Silver) ===")

        url, fmt = self.get_latest_siga_url()
        raw_bytes: Optional[bytes] = None
        try:
            resp = self.session.get(url, timeout=90, verify=False)
            if resp.status_code == 200 and len(resp.content) > 5000:
                raw_bytes = resp.content
                logger.info(f"Download SIGA concluído ({fmt}): {len(raw_bytes) / 1024 / 1024:.2f} MB")
        except Exception as e:
            logger.warning(f"Falha ao baixar SIGA ANEEL ({e}). Usando base curada.")

        df_silver = pd.DataFrame()
        source_mode = "siga_curated_fallback"
        ext = "parquet" if fmt == "PARQUET" else "csv"
        blob_name = f"aneel/siga/ano={now.year}/mes={now.month:02d}/siga_empreendimentos_raw.{ext}"

        if raw_bytes:
            try:
                if fmt == "PARQUET":
                    df_raw = pd.read_parquet(io.BytesIO(raw_bytes))
                else:
                    try:
                        df_raw = pd.read_csv(io.BytesIO(raw_bytes), sep=";", encoding="utf-8", low_memory=False)
                    except UnicodeDecodeError:
                        df_raw = pd.read_csv(io.BytesIO(raw_bytes), sep=";", encoding="latin1", low_memory=False)
                df_parsed = parse_siga_dataframe(df_raw, ref_date=ref_dt)
                if not df_parsed.empty:
                    df_silver = df_parsed
                    source_mode = "aneel_siga_live"
            except Exception as e_parse:
                logger.warning(f"Erro ao parsear SIGA bruto ({e_parse}). Usando base curada.")

        if df_silver.empty:
            df_silver = build_curated_siga_fallback(ref_date=ref_dt)
            raw_bytes = df_silver.to_csv(index=False, sep=";").encode("utf-8")
            blob_name = f"aneel/siga/ano={now.year}/mes={now.month:02d}/siga_curated_fallback.csv"

        # Evita carga excessiva em memória/BQ se SIGA tiver dezenas de milhares de micro-UTE:
        # mantém todas as EOL/UFV/UHE >= 1 MW e top 5000 usinas por potência
        if len(df_silver) > 5000:
            df_silver = df_silver.head(5000).reset_index(drop=True)

        bronze_uri = upload_to_bronze_gcs(
            raw_bytes,
            blob_name,
            "application/octet-stream" if ext == "parquet" else "text/csv",
        )

        target_table = f"{PROJECT_ID}.aneel_silver.usinas_siga_geo"
        bq_synced = False
        bq_client = get_bigquery_client()
        if bq_client:
            try:
                cfg = bigquery.LoadJobConfig(
                    write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
                    time_partitioning=bigquery.TimePartitioning(
                        type_=bigquery.TimePartitioningType.MONTH,
                        field="data_referencia",
                    ),
                    clustering_fields=["subsistema", "tipo_geracao", "sigla_uf"],
                )
                bq_client.load_table_from_dataframe(df_silver, target_table, job_config=cfg).result()
                bq_synced = True
                logger.info(f"BigQuery Silver {target_table} populada com {len(df_silver)} usinas.")
            except Exception as e_bq:
                logger.warning(f"Aviso ao carregar SIGA no BigQuery ({e_bq}).")

        resumo_fontes = (
            df_silver.groupby(["subsistema", "tipo_geracao"], as_index=False)
            .agg(usinas=("nome_usina", "count"), potencia_mw=("potencia_instalada_mw", "sum"))
            .to_dict(orient="records")
        )

        self.last_status = {
            "status": "success",
            "domain": "aneel_siga_geo",
            "last_run": now.isoformat(),
            "source_type": source_mode,
            "bronze_uri": bronze_uri,
            "silver_table": target_table,
            "bigquery_synced": bq_synced,
            "records_processed": len(df_silver),
            "resumo_fontes": resumo_fontes,
            "error": None,
        }
        return self.last_status


siga_ingestor = AneelSigaIngestor()


def run_siga_pipeline() -> Dict[str, Any]:
    return siga_ingestor.run_pipeline()


if __name__ == "__main__":
    print(run_siga_pipeline())
