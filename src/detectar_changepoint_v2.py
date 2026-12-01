"""Etapa 4 - Pontos de mudança (STL + PELT) revisados.

Correções em relação a detectar_changepoint.py (Etapa 3):
  - uma análise por município e doença (não mais a soma dos municípios);
  - nenhuma ausência é convertida em zero (a cauda ausente de zika já é descartada em series_utils);
  - penalidade explícita e com análise de sensibilidade, em vez de pen=10 fixo.

Método: STL robusto (período 52) sobre log1p(casos); PELT (custo l2, tamanho mínimo de segmento
de 26 semanas) sobre a série dessazonalizada (log1p - componente sazonal). A penalidade é
mult * 2 * sigma2 * ln(n), com sigma2 estimado por MAD das primeiras diferenças. O resultado é
muito sensível a mult; por isso são reportados mult = 5, 20 e 50, e o 20 é usado nas figuras.
"""
import warnings
import numpy as np
import pandas as pd
import ruptures as rpt
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from statsmodels.tsa.seasonal import STL
from series_utils import carregar_series, PROC, SAIDA

warnings.filterwarnings("ignore")
MULTS = [5, 20, 50]
PRINCIPAL = 20
MIN_SEG = 26


def sigma2(x):
    d = np.diff(x)
    return (1.4826 * np.median(np.abs(d - np.median(d)))) ** 2 / 2


def main():
    series = carregar_series()
    pontos, sens, segs = [], [], []
    graf = {}
    for (m, di), d in sorted(series.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        y = d["y"].values
        ly = np.log1p(y)
        stl = STL(ly, period=52, robust=True).fit()
        ds = ly - np.asarray(stl.seasonal)
        n = len(ds)
        s2 = sigma2(ds)
        for mult in MULTS:
            pen = mult * 2 * s2 * np.log(n)
            bk = rpt.Pelt(model="l2", min_size=MIN_SEG).fit(ds.reshape(-1, 1)).predict(pen=pen)
            cps = bk[:-1]
            sens.append(dict(municipio=m, doenca=di, mult_penalidade=mult, n_pontos=len(cps),
                             classificacao=d["classificacao_serie"].mode()[0]))
            if mult == PRINCIPAL:
                graf[(m, di)] = (d.index, ds, cps)
                ini = [0] + cps
                fim = cps + [n]
                for a, b in zip(ini, fim):
                    segs.append(dict(municipio=m, doenca=di, inicio=d.index[a].date(),
                                     fim=d.index[b - 1].date(), semanas=b - a,
                                     mediana_casos_semana=float(np.median(y[a:b])),
                                     media_log1p_dessaz=round(float(ds[a:b].mean()), 3)))
                for c in cps:
                    pontos.append(dict(municipio=m, doenca=di, SE=int(d["SE"].iloc[c]),
                                       data=d.index[c].date(),
                                       mediana_antes=float(np.median(y[max(0, c - MIN_SEG):c])),
                                       mediana_depois=float(np.median(y[c:c + MIN_SEG]))))
    pd.DataFrame(pontos).to_csv(PROC / "pontos_mudanca.csv", index=False)
    pd.DataFrame(sens).to_csv(PROC / "sensibilidade_pontos_mudanca.csv", index=False)
    pd.DataFrame(segs).to_csv(PROC / "segmentos_pontos_mudanca.csv", index=False)

    for di in ["dengue", "chikungunya", "zika"]:
        ks = sorted(k for k in graf if k[1] == di)
        fig, axes = plt.subplots(len(ks), 1, figsize=(11, 2.3 * len(ks)), sharex=True)
        for ax, k in zip(axes, ks):
            idx, ds, cps = graf[k]
            ax.plot(idx, ds, color="#1f4e79", lw=1)
            for c in cps:
                ax.axvline(idx[c], color="#d62728", ls="--", lw=1.2)
            ax.set_ylabel(k[0].replace("_", " "), fontsize=8)
            ax.grid(alpha=.3)
        axes[0].set_title(f"{di}: pontos de mudança (PELT, penalidade {PRINCIPAL}x) na série dessazonalizada log1p")
        fig.tight_layout()
        fig.savefig(SAIDA / f"pontos_mudanca_{di}.png", dpi=110)
        plt.close(fig)
    pv = pd.DataFrame(sens).pivot_table(index=["doenca", "municipio"], columns="mult_penalidade",
                                        values="n_pontos")
    print(pv.to_string())


if __name__ == "__main__":
    main()
