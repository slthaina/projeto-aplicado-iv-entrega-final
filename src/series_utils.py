"""Utilitários comuns da Etapa 4: carga das séries semanais por município e doença.

Regras (herdadas das etapas anteriores):
- semanas ausentes NUNCA viram zero (a cauda ausente de zika 2024 é descartada);
- chikungunya e zika são usadas a partir de 2015 (2010-2014 sem circulação relevante);
- clima: apenas tempmed e umidmed (tempmin é suspeita de preenchimento artificial).
  Lacunas do clima são preenchidas pela climatologia semanal do próprio município
  (média por semana do ano) e sinalizadas na coluna clima_imputado.
"""
from pathlib import Path
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
PROC = RAIZ / "data" / "processed"
SAIDA = RAIZ / "outputs" / "etapa4"
SAIDA.mkdir(parents=True, exist_ok=True)

DOENCAS = ["dengue", "chikungunya", "zika"]
INICIO_SERIE = {"dengue": "2010-01-01", "chikungunya": "2015-01-01", "zika": "2015-01-01"}
H_MAX = 4          # horizonte máximo de previsão (RF6: 1 a 4 semanas)
N_TESTE = 104      # semanas finais reservadas para teste (walk-forward)


def carregar_series():
    """Retorna dict[(municipio, doenca)] -> DataFrame semanal (índice = data de início da SE)."""
    epi = pd.read_csv(PROC / "epidemio_semanal.csv", parse_dates=["data_iniSE"])
    clima = pd.read_csv(PROC / "epidemio_clima_semanal.csv")
    clima = clima.drop_duplicates(["SE", "municipio_geocodigo"])
    clima["geocode"] = clima["municipio_geocodigo"].astype(int)

    # SE -> data (a mesma SE tem a mesma data em todas as séries)
    mapa_data = (epi.dropna(subset=["data_iniSE"]).drop_duplicates("SE")
                 .set_index("SE")["data_iniSE"])

    series = {}
    for (muni, doenca), d in epi.groupby(["municipio", "doenca"]):
        d = d.sort_values("SE").copy()
        d["data"] = d["SE"].map(mapa_data)
        d = d[d["data"] >= pd.Timestamp(INICIO_SERIE[doenca])]
        d = d[~d["semana_ausente"]]                      # descarta cauda ausente (sem virar zero)
        geo = int(d["geocode"].iloc[0])
        c = clima[clima["geocode"] == geo][["SE", "tempmed", "umidmed"]]
        d = d.merge(c, on="SE", how="left")
        d = d.set_index("data").sort_index()
        # checagem de continuidade semanal
        passos = d.index.to_series().diff().dropna().dt.days.unique()
        assert set(passos) == {7}, f"{muni}/{doenca}: série não contínua {passos}"

        # climatologia semanal para imputar lacunas
        sem_ano = d.index.isocalendar().week.astype(int).values
        d["clima_imputado"] = d["tempmed"].isna() | d["umidmed"].isna()
        for col in ["tempmed", "umidmed"]:
            clim = d.groupby(sem_ano)[col].transform("mean")
            d[col] = d[col].fillna(clim)
        d["y"] = d["casos_est"].astype(float)
        series[(muni, doenca)] = d[["SE", "y", "tempmed", "umidmed", "clima_imputado",
                                    "classificacao_serie"]]
    return series


if __name__ == "__main__":
    s = carregar_series()
    for k, v in sorted(s.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        print(f"{k[1]:12s} {k[0]:16s} n={len(v)} {v.index.min().date()} -> {v.index.max().date()} "
              f"zeros={(v.y==0).mean():.2f} clima_imput={int(v.clima_imputado.sum())} "
              f"class={v.classificacao_serie.mode()[0]}")
