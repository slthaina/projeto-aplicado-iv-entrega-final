"""Etapa 4 - Decomposição STL e testes de estacionariedade (ADF + KPSS) por série.

Para cada município x doença:
  1. STL (período 52, robusto) sobre log1p(casos): tendência, sazonalidade, resíduo;
     força da tendência (Ft) e da sazonalidade (Fs) segundo Hyndman & Athanasopoulos (2021).
  2. ADF (H0: raiz unitária) e KPSS (H0: estacionária) sobre: nível, log1p, diferença
     simples e diferença sazonal (52) do log1p. Conclusão combinada:
       ADF rejeita H0 e KPSS não rejeita  -> estacionária
       ADF não rejeita e KPSS rejeita     -> não estacionária
       demais combinações                 -> inconclusiva
"""
import warnings
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.stattools import adfuller, kpss

from series_utils import carregar_series, SAIDA, PROC

warnings.filterwarnings("ignore")
ALFA = 0.05


def forca(resid, outro):
    return float(max(0.0, 1 - np.var(resid) / np.var(resid + outro)))


def testes(x):
    x = pd.Series(x).dropna().values
    if len(x) < 30 or np.std(x) == 0:
        return dict(adf_p=np.nan, kpss_p=np.nan, conclusao="série constante/curta")
    adf_p = adfuller(x, autolag="AIC")[1]
    kpss_p = kpss(x, regression="c", nlags="auto")[1]
    if adf_p < ALFA and kpss_p > ALFA:
        c = "estacionária"
    elif adf_p >= ALFA and kpss_p <= ALFA:
        c = "não estacionária"
    else:
        c = "inconclusiva"
    return dict(adf_p=adf_p, kpss_p=kpss_p, conclusao=c)


def main():
    series = carregar_series()
    linhas_dec, linhas_est = [], []
    for (muni, doenca), d in sorted(series.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        y = d["y"]
        ly = np.log1p(y)
        stl = STL(ly, period=52, robust=True).fit()
        Ft = forca(stl.resid.values, stl.trend.values)
        Fs = forca(stl.resid.values, stl.seasonal.values)
        # semana do pico sazonal (média do componente sazonal por semana do ano)
        sem = d.index.isocalendar().week.astype(int).clip(upper=52).values
        pico = int(pd.Series(stl.seasonal.values).groupby(sem).mean().idxmax())
        linhas_dec.append(dict(municipio=muni, doenca=doenca, n=len(d),
                               forca_tendencia=round(Ft, 3), forca_sazonalidade=round(Fs, 3),
                               semana_pico_sazonal=pico,
                               classificacao=d["classificacao_serie"].mode()[0]))

        variantes = {
            "nível": y,
            "log1p": ly,
            "log1p, diferença (d=1)": ly.diff(),
            "log1p, dif. sazonal (D=1, 52)": ly.diff(52),
            "log1p, d=1 e D=1": ly.diff().diff(52),
        }
        for nome, x in variantes.items():
            r = testes(x)
            linhas_est.append(dict(municipio=muni, doenca=doenca, transformacao=nome,
                                   adf_p=round(r["adf_p"], 4), kpss_p=round(r["kpss_p"], 4),
                                   conclusao=r["conclusao"]))

        # figura da decomposição
        fig, ax = plt.subplots(4, 1, figsize=(11, 8), sharex=True)
        for a, (ser, rot) in zip(ax, [(ly, "log1p(casos)"), (stl.trend, "Tendência"),
                                      (stl.seasonal, "Sazonalidade"), (stl.resid, "Resíduo")]):
            a.plot(d.index, ser, lw=1.1, color="#1f4e79")
            a.set_ylabel(rot)
            a.grid(alpha=.3)
        ax[0].set_title(f"STL - {doenca} - {muni.replace('_', ' ')} (Ft={Ft:.2f}, Fs={Fs:.2f})")
        fig.tight_layout()
        fig.savefig(SAIDA / f"stl_{doenca}_{muni}.png", dpi=110)
        plt.close(fig)
        print("ok", doenca, muni, f"Ft={Ft:.2f} Fs={Fs:.2f} pico=SE{pico}")

    dec = pd.DataFrame(linhas_dec)
    est = pd.DataFrame(linhas_est)
    dec.to_csv(PROC / "decomposicao_stl_resumo.csv", index=False)
    est.to_csv(PROC / "testes_estacionariedade.csv", index=False)

    # d e D sugeridos: menor transformação que o par ADF+KPSS classifica como estacionária
    ordem = ["log1p", "log1p, diferença (d=1)", "log1p, dif. sazonal (D=1, 52)", "log1p, d=1 e D=1"]
    dd = {"log1p": (0, 0), "log1p, diferença (d=1)": (1, 0),
          "log1p, dif. sazonal (D=1, 52)": (0, 1), "log1p, d=1 e D=1": (1, 1)}
    sug = []
    for (m, di), g in est.groupby(["municipio", "doenca"]):
        escolha = None
        for t in ordem:
            if g[g.transformacao == t].conclusao.iloc[0] == "estacionária":
                escolha = t
                break
        sug.append(dict(municipio=m, doenca=di,
                        transformacao_sugerida=escolha or "nenhuma estacionária (usar d=1)",
                        d=dd[escolha][0] if escolha else 1, D=dd[escolha][1] if escolha else 0))
    pd.DataFrame(sug).to_csv(PROC / "ordem_diferenciacao_sugerida.csv", index=False)
    print(dec.to_string(index=False))
    print(pd.DataFrame(sug).to_string(index=False))


if __name__ == "__main__":
    main()
