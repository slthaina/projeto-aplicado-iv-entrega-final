"""Etapa 4 - Consolida previsões walk-forward, calcula métricas e gera figuras."""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from series_utils import SAIDA, PROC

PARCIAL = SAIDA / "parcial"
ORDEM_MODELOS = ["ingenuo", "sazonal_ingenuo", "media_movel_4",
                 "SARIMAX_sazonal", "SARIMAX_clima", "XGBoost_nivel_sazonal", "XGBoost_nivel_clima",
                 "XGBoost_delta_sazonal", "XGBoost_delta_clima"]


def smape(y, f):
    den = np.abs(y) + np.abs(f)
    return float(np.mean(np.where(den == 0, 0.0, 2 * np.abs(y - f) / np.where(den == 0, 1, den))) * 100)


def main():
    prev = pd.concat([pd.read_csv(f, parse_dates=["data_alvo"])
                      for f in sorted(PARCIAL.glob("previsoes_*.csv"))], ignore_index=True)
    prev.to_csv(PROC / "previsoes_walkforward.csv", index=False)

    linhas = []
    for (m, d, mod, h), g in prev.groupby(["municipio", "doenca", "modelo", "h"]):
        e = g["observado"].values - g["previsto"].values
        linhas.append(dict(municipio=m, doenca=d, modelo=mod, h=h, n=len(g),
                           MAE=np.mean(np.abs(e)), RMSE=np.sqrt(np.mean(e ** 2)),
                           sMAPE=smape(g["observado"].values, g["previsto"].values)))
    met = pd.DataFrame(linhas)
    ref = met[met.modelo == "sazonal_ingenuo"].set_index(["municipio", "doenca", "h"])["MAE"]
    ref2 = met[met.modelo == "ingenuo"].set_index(["municipio", "doenca", "h"])["MAE"]
    chave = list(zip(met.municipio, met.doenca, met.h))
    met["MAE_rel_sazonal"] = met["MAE"].values / ref.loc[chave].values
    met["MAE_rel_ingenuo"] = met["MAE"].values / ref2.loc[chave].values
    met.round(4).to_csv(PROC / "metricas_modelos.csv", index=False)

    # resumo por doença x modelo x horizonte (mediana entre municípios da MAE relativa)
    res = (met.groupby(["doenca", "modelo", "h"])
           .agg(MAE_rel_ingenuo_mediana=("MAE_rel_ingenuo", "median"),
                MAE_rel_sazonal_mediana=("MAE_rel_sazonal", "median"),
                sMAPE_medio=("sMAPE", "mean")).reset_index())
    res.round(3).to_csv(PROC / "resumo_metricas_modelos.csv", index=False)

    # melhor modelo por série e horizonte (menor RMSE)
    melhor = met.loc[met.groupby(["municipio", "doenca", "h"])["RMSE"].idxmin()]
    melhor[["municipio", "doenca", "h", "modelo", "MAE", "RMSE"]].round(2).to_csv(
        PROC / "melhor_modelo_por_serie.csv", index=False)

    pd.set_option("display.width", 200)
    piv = res.pivot_table(index=["doenca", "modelo"], columns="h", values="MAE_rel_ingenuo_mediana")
    piv = piv.reindex(ORDEM_MODELOS, level=1)
    print("MAE relativa ao ingênuo (mediana entre municípios; <1 = melhor que o ingênuo)")
    print(piv.round(2).to_string())
    print("\nContagem de séries (de 5) em que cada modelo tem menor RMSE, por doença e horizonte")
    print(melhor.groupby(["doenca", "h", "modelo"]).size().unstack(fill_value=0).to_string())

    # figuras: teste, h=4
    cores = {"observado": "black", "sazonal_ingenuo": "#999999", "SARIMAX_clima": "#d62728",
             "XGBoost_delta_clima": "#1f77b4"}
    for doenca, g in prev.groupby("doenca"):
        munis = sorted(g.municipio.unique())
        fig, axes = plt.subplots(len(munis), 1, figsize=(11, 2.6 * len(munis)), sharex=True)
        for ax, m in zip(np.atleast_1d(axes), munis):
            gm = g[(g.municipio == m) & (g.h == 4)]
            obs = gm[gm.modelo == "ingenuo"].set_index("data_alvo")["observado"]
            ax.plot(obs.index, obs.values, color="black", lw=1.6, label="observado")
            for mod in ["sazonal_ingenuo", "SARIMAX_clima", "XGBoost_delta_clima"]:
                s = gm[gm.modelo == mod].set_index("data_alvo")["previsto"]
                ax.plot(s.index, s.values, color=cores[mod], lw=1.1, label=mod)
            ax.set_ylabel(m.replace("_", " "), fontsize=8)
            ax.grid(alpha=.3)
        np.atleast_1d(axes)[0].legend(ncol=4, fontsize=8, loc="upper left")
        np.atleast_1d(axes)[0].set_title(f"{doenca}: previsão 4 semanas à frente no período de teste")
        fig.tight_layout()
        fig.savefig(SAIDA / f"previsoes_h4_{doenca}.png", dpi=110)
        plt.close(fig)


if __name__ == "__main__":
    main()
