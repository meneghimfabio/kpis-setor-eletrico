"""
Catálogo Geoespacial de Referência do Setor Elétrico Brasileiro (Onda 1).

Mapeia as 27 Unidades Federativas para seus subsistemas do SIN e centroides de capitais (IBGE),
os 15 polos das principais concessionárias de distribuição (alinhados ao PRODIST/ANEEL) e
os 4 centroides operacionais dos subsistemas do SIN.
"""

from types import MappingProxyType
from typing import Dict, Any, List, Optional

UF_TO_SUBSYSTEM: MappingProxyType = MappingProxyType({
    "SP": "SE_CO", "RJ": "SE_CO", "MG": "SE_CO", "ES": "SE_CO",
    "GO": "SE_CO", "MT": "SE_CO", "MS": "SE_CO", "DF": "SE_CO",
    "RS": "S", "SC": "S", "PR": "S",
    "BA": "NE", "PE": "NE", "CE": "NE", "MA": "NE",
    "PB": "NE", "RN": "NE", "AL": "NE", "SE": "NE", "PI": "NE",
    "PA": "N", "AM": "N", "TO": "N", "RO": "N",
    "AP": "N", "AC": "N", "RR": "N",
})

UF_CAPITALS_GEO: tuple = (
    {"sigla_uf": "AC", "capital": "Rio Branco", "cod_municipio_ibge": "1200401", "subsistema": "N", "latitude": -9.97499, "longitude": -67.82430},
    {"sigla_uf": "AL", "capital": "Maceió", "cod_municipio_ibge": "2704302", "subsistema": "NE", "latitude": -9.66599, "longitude": -35.73500},
    {"sigla_uf": "AM", "capital": "Manaus", "cod_municipio_ibge": "1302603", "subsistema": "N", "latitude": -3.11903, "longitude": -60.02173},
    {"sigla_uf": "AP", "capital": "Macapá", "cod_municipio_ibge": "1600303", "subsistema": "N", "latitude": 0.03493, "longitude": -51.06940},
    {"sigla_uf": "BA", "capital": "Salvador", "cod_municipio_ibge": "2927408", "subsistema": "NE", "latitude": -12.97140, "longitude": -38.50140},
    {"sigla_uf": "CE", "capital": "Fortaleza", "cod_municipio_ibge": "2304400", "subsistema": "NE", "latitude": -3.73186, "longitude": -38.52667},
    {"sigla_uf": "DF", "capital": "Brasília", "cod_municipio_ibge": "5300108", "subsistema": "SE_CO", "latitude": -15.79389, "longitude": -47.88278},
    {"sigla_uf": "ES", "capital": "Vitória", "cod_municipio_ibge": "3205309", "subsistema": "SE_CO", "latitude": -20.31550, "longitude": -40.31280},
    {"sigla_uf": "GO", "capital": "Goiânia", "cod_municipio_ibge": "5208707", "subsistema": "SE_CO", "latitude": -16.68689, "longitude": -49.26479},
    {"sigla_uf": "MA", "capital": "São Luís", "cod_municipio_ibge": "2111300", "subsistema": "NE", "latitude": -2.53073, "longitude": -44.30680},
    {"sigla_uf": "MG", "capital": "Belo Horizonte", "cod_municipio_ibge": "3106200", "subsistema": "SE_CO", "latitude": -19.91668, "longitude": -43.93449},
    {"sigla_uf": "MS", "capital": "Campo Grande", "cod_municipio_ibge": "5002704", "subsistema": "SE_CO", "latitude": -20.46971, "longitude": -54.62012},
    {"sigla_uf": "MT", "capital": "Cuiabá", "cod_municipio_ibge": "5103403", "subsistema": "SE_CO", "latitude": -15.60141, "longitude": -56.09789},
    {"sigla_uf": "PA", "capital": "Belém", "cod_municipio_ibge": "1501402", "subsistema": "N", "latitude": -1.45575, "longitude": -48.49018},
    {"sigla_uf": "PB", "capital": "João Pessoa", "cod_municipio_ibge": "2507507", "subsistema": "NE", "latitude": -7.11950, "longitude": -34.84501},
    {"sigla_uf": "PE", "capital": "Recife", "cod_municipio_ibge": "2611606", "subsistema": "NE", "latitude": -8.04756, "longitude": -34.87700},
    {"sigla_uf": "PI", "capital": "Teresina", "cod_municipio_ibge": "2211001", "subsistema": "NE", "latitude": -5.09200, "longitude": -42.80380},
    {"sigla_uf": "PR", "capital": "Curitiba", "cod_municipio_ibge": "4106902", "subsistema": "S", "latitude": -25.42895, "longitude": -49.26714},
    {"sigla_uf": "RJ", "capital": "Rio de Janeiro", "cod_municipio_ibge": "3304557", "subsistema": "SE_CO", "latitude": -22.90685, "longitude": -43.17290},
    {"sigla_uf": "RN", "capital": "Natal", "cod_municipio_ibge": "2408102", "subsistema": "NE", "latitude": -5.77926, "longitude": -35.20092},
    {"sigla_uf": "RO", "capital": "Porto Velho", "cod_municipio_ibge": "1100205", "subsistema": "N", "latitude": -8.76077, "longitude": -63.89990},
    {"sigla_uf": "RR", "capital": "Boa Vista", "cod_municipio_ibge": "1400100", "subsistema": "N", "latitude": 2.82350, "longitude": -60.67583},
    {"sigla_uf": "RS", "capital": "Porto Alegre", "cod_municipio_ibge": "4314902", "subsistema": "S", "latitude": -30.03465, "longitude": -51.21766},
    {"sigla_uf": "SC", "capital": "Florianópolis", "cod_municipio_ibge": "4205407", "subsistema": "S", "latitude": -27.59538, "longitude": -48.54805},
    {"sigla_uf": "SE", "capital": "Aracaju", "cod_municipio_ibge": "2800308", "subsistema": "NE", "latitude": -10.94725, "longitude": -37.07308},
    {"sigla_uf": "SP", "capital": "São Paulo", "cod_municipio_ibge": "3550308", "subsistema": "SE_CO", "latitude": -23.55052, "longitude": -46.63331},
    {"sigla_uf": "TO", "capital": "Palmas", "cod_municipio_ibge": "1721000", "subsistema": "N", "latitude": -10.18403, "longitude": -48.33365},
)

SECONDARY_MMGD_MUNICIPALITIES: tuple = (
    {"sigla_uf": "SP", "nome_municipio": "Campinas", "cod_municipio_ibge": "3509502", "subsistema": "SE_CO", "distribuidora": "CPFL_PAULISTA", "latitude": -22.90994, "longitude": -47.06263},
    {"sigla_uf": "SP", "nome_municipio": "Ribeirão Preto", "cod_municipio_ibge": "3543402", "subsistema": "SE_CO", "distribuidora": "CPFL_PAULISTA", "latitude": -21.17040, "longitude": -47.81032},
    {"sigla_uf": "MG", "nome_municipio": "Uberlândia", "cod_municipio_ibge": "3170206", "subsistema": "SE_CO", "distribuidora": "CEMIG_D", "latitude": -18.91861, "longitude": -48.27722},
    {"sigla_uf": "PR", "nome_municipio": "Londrina", "cod_municipio_ibge": "4113700", "subsistema": "S", "distribuidora": "COPEL_DIS", "latitude": -23.30445, "longitude": -51.16958},
    {"sigla_uf": "RS", "nome_municipio": "Caxias do Sul", "cod_municipio_ibge": "4305108", "subsistema": "S", "distribuidora": "RGE_SUL", "latitude": -29.16778, "longitude": -51.17944},
    {"sigla_uf": "BA", "nome_municipio": "Feira de Santana", "cod_municipio_ibge": "2910800", "subsistema": "NE", "distribuidora": "NEOENERGIA_COELBA", "latitude": -12.26643, "longitude": -38.96629},
    {"sigla_uf": "SC", "nome_municipio": "Joinville", "cod_municipio_ibge": "4209102", "subsistema": "S", "distribuidora": "CELESC", "latitude": -26.30444, "longitude": -48.84556},
)

DISTRIBUTOR_HUBS_GEO: tuple = (
    {"polo_id": "DIST-CPFL_PAULISTA", "distribuidora": "CPFL_PAULISTA", "nome": "CPFL Paulista", "sigla_uf": "SP", "subsistema": "SE_CO", "latitude": -22.90994, "longitude": -47.06263, "dec_meta_ref": 8.10, "fec_meta_ref": 5.40},
    {"polo_id": "DIST-ENEL_SP", "distribuidora": "ENEL_SP", "nome": "Enel São Paulo", "sigla_uf": "SP", "subsistema": "SE_CO", "latitude": -23.55052, "longitude": -46.63331, "dec_meta_ref": 9.20, "fec_meta_ref": 5.80},
    {"polo_id": "DIST-CEMIG_D", "distribuidora": "CEMIG_D", "nome": "Cemig Distribuição", "sigla_uf": "MG", "subsistema": "SE_CO", "latitude": -19.91668, "longitude": -43.93449, "dec_meta_ref": 9.50, "fec_meta_ref": 6.00},
    {"polo_id": "DIST-COPEL_DIS", "distribuidora": "COPEL_DIS", "nome": "Copel", "sigla_uf": "PR", "subsistema": "S", "latitude": -25.42895, "longitude": -49.26714, "dec_meta_ref": 8.50, "fec_meta_ref": 5.80},
    {"polo_id": "DIST-CELESC", "distribuidora": "CELESC", "nome": "Celesc", "sigla_uf": "SC", "subsistema": "S", "latitude": -27.59538, "longitude": -48.54805, "dec_meta_ref": 10.20, "fec_meta_ref": 7.10},
    {"polo_id": "DIST-RGE_SUL", "distribuidora": "RGE_SUL", "nome": "RGE Sul", "sigla_uf": "RS", "subsistema": "S", "latitude": -29.16778, "longitude": -51.17944, "dec_meta_ref": 11.50, "fec_meta_ref": 6.80},
    {"polo_id": "DIST-LIGHT", "distribuidora": "LIGHT", "nome": "Light", "sigla_uf": "RJ", "subsistema": "SE_CO", "latitude": -22.90685, "longitude": -43.17290, "dec_meta_ref": 9.80, "fec_meta_ref": 5.20},
    {"polo_id": "DIST-NEOENERGIA_COELBA", "distribuidora": "NEOENERGIA_COELBA", "nome": "Neoenergia Coelba", "sigla_uf": "BA", "subsistema": "NE", "latitude": -12.97140, "longitude": -38.50140, "dec_meta_ref": 12.00, "fec_meta_ref": 7.00},
    {"polo_id": "DIST-EQUATORIAL_GO", "distribuidora": "EQUATORIAL_GO", "nome": "Equatorial Goiás", "sigla_uf": "GO", "subsistema": "SE_CO", "latitude": -16.68689, "longitude": -49.26479, "dec_meta_ref": 12.50, "fec_meta_ref": 8.00},
    {"polo_id": "DIST-EQUATORIAL_PA", "distribuidora": "EQUATORIAL_PA", "nome": "Equatorial Pará", "sigla_uf": "PA", "subsistema": "N", "latitude": -1.45575, "longitude": -48.49018, "dec_meta_ref": 17.20, "fec_meta_ref": 10.80},
    {"polo_id": "DIST-EQUATORIAL_MA", "distribuidora": "EQUATORIAL_MA", "nome": "Equatorial Maranhão", "sigla_uf": "MA", "subsistema": "NE", "latitude": -2.53073, "longitude": -44.30680, "dec_meta_ref": 16.50, "fec_meta_ref": 10.20},
    {"polo_id": "DIST-NEOENERGIA_PERNAMBUCO", "distribuidora": "NEOENERGIA_PERNAMBUCO", "nome": "Neoenergia Pernambuco", "sigla_uf": "PE", "subsistema": "NE", "latitude": -8.04756, "longitude": -34.87700, "dec_meta_ref": 12.80, "fec_meta_ref": 7.50},
    {"polo_id": "DIST-ENERGISA_MT", "distribuidora": "ENERGISA_MT", "nome": "Energisa Mato Grosso", "sigla_uf": "MT", "subsistema": "SE_CO", "latitude": -15.60141, "longitude": -56.09789, "dec_meta_ref": 14.50, "fec_meta_ref": 9.10},
    {"polo_id": "DIST-CEEE_EQUATORIAL", "distribuidora": "CEEE_EQUATORIAL", "nome": "CEEE Equatorial", "sigla_uf": "RS", "subsistema": "S", "latitude": -30.03465, "longitude": -51.21766, "dec_meta_ref": 12.20, "fec_meta_ref": 7.40},
    {"polo_id": "DIST-ENEL_RJ", "distribuidora": "ENEL_RJ", "nome": "Enel Distribuição Rio", "sigla_uf": "RJ", "subsistema": "SE_CO", "latitude": -22.88320, "longitude": -43.10340, "dec_meta_ref": 11.80, "fec_meta_ref": 6.90},
)

SUBSYSTEM_HUBS_GEO: tuple = (
    {"polo_id": "SUB-SE_CO", "distribuidora": "SUBSISTEMA_SE_CO", "nome": "Subsistema Sudeste / Centro-Oeste", "sigla_uf": "SP", "subsistema": "SE_CO", "latitude": -21.50000, "longitude": -47.00000},
    {"polo_id": "SUB-S", "distribuidora": "SUBSISTEMA_S", "nome": "Subsistema Sul", "sigla_uf": "PR", "subsistema": "S", "latitude": -27.50000, "longitude": -50.50000},
    {"polo_id": "SUB-NE", "distribuidora": "SUBSISTEMA_NE", "nome": "Subsistema Nordeste", "sigla_uf": "BA", "subsistema": "NE", "latitude": -9.50000, "longitude": -39.50000},
    {"polo_id": "SUB-N", "distribuidora": "SUBSISTEMA_N", "nome": "Subsistema Norte", "sigla_uf": "PA", "subsistema": "N", "latitude": -3.00000, "longitude": -52.00000},
)

HYDRO_BASINS_GEO: tuple = (
    {"polo_id": "BACIA-PARANA", "bacia_id": "PARANA", "distribuidora": "BACIA_PARANA", "nom_bacia": "Bacia do Paraná", "nome": "Bacia do Paraná", "sigla_uf": "SP", "subsistema": "SE_CO", "latitude": -20.75000, "longitude": -51.62000, "capacidade_uhe_mw": 24800.0, "mlt_referencia_mwmed": 14200.0},
    {"polo_id": "BACIA-GRANDE", "bacia_id": "GRANDE", "distribuidora": "BACIA_GRANDE", "nom_bacia": "Bacia do Rio Grande", "nome": "Bacia do Rio Grande", "sigla_uf": "MG", "subsistema": "SE_CO", "latitude": -20.12000, "longitude": -47.78000, "capacidade_uhe_mw": 7650.0, "mlt_referencia_mwmed": 5400.0},
    {"polo_id": "BACIA-PARANAIBA", "bacia_id": "PARANAIBA", "distribuidora": "BACIA_PARANAIBA", "nom_bacia": "Bacia do Paranaíba", "nome": "Bacia do Paranaíba", "sigla_uf": "GO", "subsistema": "SE_CO", "latitude": -18.41000, "longitude": -49.21000, "capacidade_uhe_mw": 6980.0, "mlt_referencia_mwmed": 4850.0},
    {"polo_id": "BACIA-IGUACU", "bacia_id": "IGUACU", "distribuidora": "BACIA_IGUACU", "nom_bacia": "Bacia do Iguaçu", "nome": "Bacia do Iguaçu", "sigla_uf": "PR", "subsistema": "S", "latitude": -25.85000, "longitude": -52.12000, "capacidade_uhe_mw": 6840.0, "mlt_referencia_mwmed": 3420.0},
    {"polo_id": "BACIA-URUGUAI", "bacia_id": "URUGUAI", "distribuidora": "BACIA_URUGUAI", "nom_bacia": "Bacia do Uruguai", "nome": "Bacia do Uruguai", "sigla_uf": "RS", "subsistema": "S", "latitude": -27.45000, "longitude": -52.28000, "capacidade_uhe_mw": 4620.0, "mlt_referencia_mwmed": 2950.0},
    {"polo_id": "BACIA-SAO_FRANCISCO", "bacia_id": "SAO_FRANCISCO", "distribuidora": "BACIA_SAO_FRANCISCO", "nom_bacia": "Bacia do São Francisco", "nome": "Bacia do São Francisco", "sigla_uf": "BA", "subsistema": "NE", "latitude": -9.42000, "longitude": -40.85000, "capacidade_uhe_mw": 10720.0, "mlt_referencia_mwmed": 4100.0},
    {"polo_id": "BACIA-TOCANTINS", "bacia_id": "TOCANTINS", "distribuidora": "BACIA_TOCANTINS", "nom_bacia": "Bacia do Tocantins", "nome": "Bacia do Tocantins", "sigla_uf": "TO", "subsistema": "N", "latitude": -6.58000, "longitude": -48.62000, "capacidade_uhe_mw": 12450.0, "mlt_referencia_mwmed": 6120.0},
    {"polo_id": "BACIA-XINGU", "bacia_id": "XINGU", "distribuidora": "BACIA_XINGU", "nom_bacia": "Bacia do Xingu", "nome": "Bacia do Xingu", "sigla_uf": "PA", "subsistema": "N", "latitude": -3.22000, "longitude": -51.95000, "capacidade_uhe_mw": 11233.0, "mlt_referencia_mwmed": 5300.0},
)

RENEWABLE_COMPLEXES_GEO: tuple = (
    {"polo_id": "REN-JOAO_CAMARA", "complexo_id": "JOAO_CAMARA", "distribuidora": "REN_JOAO_CAMARA", "nome": "Complexo Eólico João Câmara", "fonte": "EOL", "sigla_uf": "RN", "subsistema": "NE", "latitude": -5.53750, "longitude": -35.81972, "potencia_instalada_mw": 2450.0, "limite_escoamento_mw": 1950.0},
    {"polo_id": "REN-SERRA_DO_MEL", "complexo_id": "SERRA_DO_MEL", "distribuidora": "REN_SERRA_DO_MEL", "nome": "Complexo Eólico Serra do Mel", "fonte": "EOL", "sigla_uf": "RN", "subsistema": "NE", "latitude": -5.17222, "longitude": -37.02861, "potencia_instalada_mw": 1820.0, "limite_escoamento_mw": 1480.0},
    {"polo_id": "REN-ARARIPE", "complexo_id": "ARARIPE", "distribuidora": "REN_ARARIPE", "nome": "Complexo Eólico Chapada do Araripe", "fonte": "EOL", "sigla_uf": "PE", "subsistema": "NE", "latitude": -7.75000, "longitude": -40.55000, "potencia_instalada_mw": 1680.0, "limite_escoamento_mw": 1350.0},
    {"polo_id": "REN-CAMPO_FORMOSO", "complexo_id": "CAMPO_FORMOSO", "distribuidora": "REN_CAMPO_FORMOSO", "nome": "Complexo Eólico Campo Formoso", "fonte": "EOL", "sigla_uf": "BA", "subsistema": "NE", "latitude": -10.50861, "longitude": -40.32139, "potencia_instalada_mw": 2150.0, "limite_escoamento_mw": 1720.0},
    {"polo_id": "REN-LAGOA_DOS_VENTOS", "complexo_id": "LAGOA_DOS_VENTOS", "distribuidora": "REN_LAGOA_DOS_VENTOS", "nome": "Complexo Eólico Lagoa dos Ventos", "fonte": "EOL", "sigla_uf": "PI", "subsistema": "NE", "latitude": -8.15000, "longitude": -41.05000, "potencia_instalada_mw": 1960.0, "limite_escoamento_mw": 1550.0},
    {"polo_id": "REN-ACARAU", "complexo_id": "ACARAU", "distribuidora": "REN_ACARAU", "nome": "Complexo Eólico Litoral Oeste (Acaraú)", "fonte": "EOL", "sigla_uf": "CE", "subsistema": "NE", "latitude": -2.88556, "longitude": -40.12000, "potencia_instalada_mw": 1540.0, "limite_escoamento_mw": 1320.0},
    {"polo_id": "REN-OSORIO", "complexo_id": "OSORIO", "distribuidora": "REN_OSORIO", "nome": "Complexo Eólico Osório / Litoral RS", "fonte": "EOL", "sigla_uf": "RS", "subsistema": "S", "latitude": -29.88667, "longitude": -50.26972, "potencia_instalada_mw": 1120.0, "limite_escoamento_mw": 980.0},
    {"polo_id": "REN-JANAUBA", "complexo_id": "JANAUBA", "distribuidora": "REN_JANAUBA", "nome": "Complexo Solar Janaúba / Norte MG", "fonte": "UFV", "sigla_uf": "MG", "subsistema": "SE_CO", "latitude": -15.80250, "longitude": -43.30889, "potencia_instalada_mw": 2850.0, "limite_escoamento_mw": 2400.0},
    {"polo_id": "REN-BOM_JESUS_LAPA", "complexo_id": "BOM_JESUS_LAPA", "distribuidora": "REN_BOM_JESUS_LAPA", "nome": "Complexo Solar Bom Jesus da Lapa", "fonte": "UFV", "sigla_uf": "BA", "subsistema": "NE", "latitude": -13.25500, "longitude": -43.41806, "potencia_instalada_mw": 1950.0, "limite_escoamento_mw": 1450.0},
    {"polo_id": "REN-SAO_GONCALO", "complexo_id": "SAO_GONCALO", "distribuidora": "REN_SAO_GONCALO", "nome": "Complexo Solar São Gonçalo", "fonte": "UFV", "sigla_uf": "PI", "subsistema": "NE", "latitude": -8.85000, "longitude": -45.28000, "potencia_instalada_mw": 1720.0, "limite_escoamento_mw": 1300.0},
)

_UF_CAPITALS_INDEX: Dict[str, Dict[str, Any]] = {item["sigla_uf"]: dict(item) for item in UF_CAPITALS_GEO}
_DISTRIBUTOR_HUBS_INDEX: Dict[str, Dict[str, Any]] = {item["distribuidora"]: dict(item) for item in DISTRIBUTOR_HUBS_GEO}


def get_uf_subsystem(uf: str) -> str:
    """Retorna o subsistema do SIN correspondente à UF informada (padrão SE_CO)."""
    return UF_TO_SUBSYSTEM.get(str(uf or "").strip().upper(), "SE_CO")


def get_uf_geo(uf: str) -> Optional[Dict[str, Any]]:
    """Retorna metadados geográficos da capital de uma UF."""
    item = _UF_CAPITALS_INDEX.get(str(uf or "").strip().upper())
    return dict(item) if item else None


def get_distributor_hub(distribuidora: str) -> Optional[Dict[str, Any]]:
    """Retorna o polo geográfico de referência da distribuidora."""
    item = _DISTRIBUTOR_HUBS_INDEX.get(str(distribuidora or "").strip().upper())
    return dict(item) if item else None


def get_hydro_basins() -> List[Dict[str, Any]]:
    """Retorna as 8 principais bacias hidrográficas do SIN com coordenadas e MLT."""
    return [dict(item) for item in HYDRO_BASINS_GEO]


def get_renewable_complexes() -> List[Dict[str, Any]]:
    """Retorna os 10 principais complexos eólicos e solares do Brasil com limites de escoamento."""
    return [dict(item) for item in RENEWABLE_COMPLEXES_GEO]


def get_all_monitoring_poles() -> List[Dict[str, Any]]:
    """Retorna todos os polos de monitoramento climático (distribuidoras, subsistemas, bacias e complexos)."""
    poles: List[Dict[str, Any]] = []
    for item in DISTRIBUTOR_HUBS_GEO:
        poles.append({**item, "tipo_polo": "distribuidora"})
    for item in SUBSYSTEM_HUBS_GEO:
        poles.append({**item, "tipo_polo": "subsistema"})
    for item in HYDRO_BASINS_GEO:
        poles.append({**item, "tipo_polo": "bacia_hidrografica"})
    for item in RENEWABLE_COMPLEXES_GEO:
        poles.append({**item, "tipo_polo": "complexo_renovavel"})
    return poles
