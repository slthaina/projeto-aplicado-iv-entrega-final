"""Etapa 4 - Semanas atípicas a partir dos erros de previsão 1 semana à frente (walk-forward).

Usa o SARIMAX_sazonal (não depende das variáveis climáticas sob auditoria). Para cada série,
o erro em log e = log1p(observado) - log1p(previsto) recebe um escore robusto
z = (e - mediana) / (1,4826 * MAD). Semanas com z > 3 são "acima do esperado" (possível surto
ou mudança de notificação) e z < -3 "abaixo do esperado". Cobre apenas o período de teste
(últimas 104 semanas), único trecho com previsões fora da amostra.
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from series_utils import PROC, SAIDA

LIM = 3.0


def main():
    p = pd.read_csv(PROC / "previsoes_walkforward.csv", parse_dates=["data_alvo"])
    p = p[(p.modelo == "SARIMAX_sazonal") & (p.h == 1)].copy()
    # séries esparsas (muitos zeros) têm MAD ~ 0 e gerariam falsos alarmes: ficam de fora
    cls = pd.read_csv(PROC / "decomposicao_stl_resumo.csv")[["municipio", "doenca", "classificacao"]]
    p = p.merge(cls, on=["municipio", "doenca"], how="left")
    p = p[p.classificacao == "ok"].copy()
    p["erro_log"] = np.log1p(p["observado"]) - np.log1p(p["previsto"])
    saida = []
    for (m, d), g in p.groupby(["municipio", "doenca"]):
        e = g["erro_log"]
        mad = np.median(np.abs(e - e.median())) * 1.4826
        g = g.assign(z=(e - e.median()) / mad if mad > 0 else np.nan)
        g["classe"] = np.select([g.z > LIM, g.z < -LIM], ["acima_do_esperado", "abaixo_do_esperado"], "normal")
        saida.append(g)
    s = pd.concat(saida)
    s.to_csv(PROC / "semanas_atipicas_todas.csv", index=False)
    at = s[s.classe != "normal"].sort_values(["doenca", "municipio", "data_alvo"])
    at[["doenca", "municipio", "data_alvo", "observado", "previsto", "z", "classe"]].to_csv(
        PROC / "semanas_atipicas.csv", index=False, float_format="%.2f")
    print(at.groupby(["doenca", "classe"]).size().unstack(fill_value=0))
    print(at.groupby(["municipio", "doenca"]).size().unstack(fill_value=0))

    g = s[(s.doenca == "dengue")]
    munis = sorted(g.municipio.unique())
    fig, axes = plt.subplots(len(munis), 1, figsize=(11, 2.4 * len(munis)), sharex=True)
    for ax, m in zip(axes, munis):
        gm = g[g.municipio == m]
        ax.plot(gm.data_alvo, gm.observado, color="black", lw=1.3, label="observado")
        ax.plot(gm.data_alvo, gm.previsto, color="#d62728", lw=1, label="previsto (1 sem.)")
        a = gm[gm.classe == "acima_do_esperado"]
        ax.scatter(a.data_alvo, a.observado, color="orange", zorder=3, s=22, label="acima do esperado")
        ax.set_ylabel(m.replace("_", " "), fontsize=8)
        ax.set_yscale("log")
        ax.grid(alpha=.3)
    axes[0].legend(ncol=3, fontsize=8, loc="upper left")
    axes[0].set_title("Dengue: semanas atípicas (erro de previsão 1 semana à frente; escala log)")
    fig.tight_layout()
    fig.savefig(SAIDA / "semanas_atipicas_dengue.png", dpi=110)


if __name__ == "__main__":
    main()
