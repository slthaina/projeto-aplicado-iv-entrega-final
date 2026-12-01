"""Etapa 4 - Modelos de previsão (1 a 4 semanas à frente) com validação walk-forward.

Modelos base : ingenuo, sazonal_ingenuo (52 sem.), media_movel_4
Modelos      : SARIMAX_sazonal  (erros ARIMA + 3 harmônicos de Fourier)
               SARIMAX_clima    (idem + tempmed e umidmed defasadas 4 semanas)
               XGBoost_nivel_*  (alvo = log1p(casos); defasagens dos casos + sazonalidade; agrupado por doença)
               XGBoost_delta_*  (alvo = incremento em log em relação à última semana observada)
               sufixo _clima    inclui variáveis climáticas defasadas; _sazonal não inclui

Protocolo: as últimas N_TESTE (104) semanas de cada série são o teste. Para cada semana de origem o
modelo só enxerga dados até a origem e prevê h=1..4. Os parâmetros são reestimados a cada REFIT
semanas (janela expansiva). O ajuste é feito em log1p(casos); as previsões voltam para a escala
original (expm1, truncadas em zero). A ordem d vem dos testes ADF/KPSS (ordem_diferenciacao_sugerida.csv);
p e q são escolhidos por AIC apenas com os dados de treino.
"""
import sys
import time
import warnings
import numpy as np
import pandas as pd
import xgboost as xgb
from statsmodels.tsa.statespace.sarimax import SARIMAX

from series_utils import carregar_series, SAIDA, PROC, H_MAX, N_TESTE

warnings.filterwarnings("ignore")
REFIT = 26
K_FOURIER = 3
LAG_CLIMA = 4          # >= H_MAX: o clima defasado já é conhecido na origem
PARCIAL = SAIDA / "parcial"
PARCIAL.mkdir(exist_ok=True)


# ----------------------------------------------------------------- utilidades
def fourier(index, K=K_FOURIER):
    t = index.dayofyear.values / 365.25
    cols = []
    for k in range(1, K + 1):
        cols += [np.sin(2 * np.pi * k * t), np.cos(2 * np.pi * k * t)]
    return np.column_stack(cols)


def alvos_teste(n):
    return range(n - N_TESTE, n)


def origens(n):
    return list(range(n - N_TESTE - H_MAX, n - 1))


def registra(lista, muni, doenca, modelo, h, idx, y, alvo, prev):
    lista.append(dict(municipio=muni, doenca=doenca, modelo=modelo, h=h,
                      data_alvo=idx[alvo], observado=y[alvo], previsto=float(max(prev, 0.0))))


# ------------------------------------------------------------------ baselines
def baselines(muni, doenca, idx, y, saida):
    n = len(y)
    for h in range(1, H_MAX + 1):
        for j in alvos_teste(n):
            o = j - h
            registra(saida, muni, doenca, "ingenuo", h, idx, y, j, y[o])
            registra(saida, muni, doenca, "sazonal_ingenuo", h, idx, y, j, y[j - 52])
            registra(saida, muni, doenca, "media_movel_4", h, idx, y, j, y[o - 3:o + 1].mean())


# -------------------------------------------------------------------- SARIMAX
def escolhe_ordem(ly_tr, X_tr, d):
    melhor, ordem = np.inf, (1, d, 0)
    for p in range(0, 3):
        for q in range(0, 2):
            try:
                m = SARIMAX(ly_tr, exog=X_tr, order=(p, d, q), trend="c" if d == 0 else "n",
                            enforce_stationarity=False, enforce_invertibility=False)
                r = m.fit(disp=False, maxiter=100)
                if np.isfinite(r.aic) and r.aic < melhor:
                    melhor, ordem = r.aic, (p, d, q)
            except Exception:
                continue
    return ordem


def sarimax_wf(muni, doenca, idx, y, ly, X, d, nome, saida):
    n = len(y)
    ntr = n - N_TESTE
    ordem = escolhe_ordem(ly[:ntr], X[:ntr], d)
    trend = "c" if d == 0 else "n"
    res, params = None, None
    for k, o in enumerate(origens(n)):
        try:
            if k % REFIT == 0 or res is None:
                m = SARIMAX(ly[:o + 1], exog=X[:o + 1], order=ordem, trend=trend,
                            enforce_stationarity=False, enforce_invertibility=False)
                res = m.fit(disp=False, maxiter=100, start_params=params)
                params = res.params
            else:
                res = res.append(ly[o:o + 1], exog=X[o:o + 1], refit=False)
            s = min(H_MAX, n - 1 - o)
            fc = res.forecast(steps=s, exog=X[o + 1:o + 1 + s])
            for i in range(s):
                alvo = o + 1 + i
                if alvo >= ntr:
                    registra(saida, muni, doenca, nome, i + 1, idx, y, alvo, np.expm1(fc[i]))
        except Exception as e:  # fallback: repete a última previsão válida via ingênuo em log
            print(f"   aviso SARIMAX {muni}/{doenca}/{nome} origem {o}: {str(e)[:60]}")
            for i in range(min(H_MAX, n - 1 - o)):
                alvo = o + 1 + i
                if alvo >= ntr:
                    registra(saida, muni, doenca, nome, i + 1, idx, y, alvo, y[o])
    return ordem


# -------------------------------------------------------------------- XGBoost
def features(d, h, usar_clima):
    ly = pd.Series(np.log1p(d["y"].values), index=d.index)
    f = pd.DataFrame(index=range(len(ly)))
    for L in range(8):
        f[f"ly_l{L}"] = ly.shift(L).values
    f["media4"] = ly.rolling(4).mean().values
    f["dif1"] = (ly - ly.shift(1)).values
    f["saz_ref"] = ly.shift(52 - h).values                        # casos na mesma semana, 1 ano antes
    t_alvo = d.index.shift(h, freq="7D").dayofyear.values / 365.25  # semana do alvo
    f["sin_alvo"] = np.sin(2 * np.pi * t_alvo)
    f["cos_alvo"] = np.cos(2 * np.pi * t_alvo)
    if usar_clima:
        for col in ["tempmed", "umidmed"]:
            s = pd.Series(d[col].values)
            f[f"{col}_l0"] = s.values
            f[f"{col}_l2"] = s.shift(2).values
            f[f"{col}_l4"] = s.shift(4).values
    alvo = ly.shift(-h).values
    return f, alvo


def xgb_wf(doenca, dsub, usar_clima, nome, saida, delta=False):
    munis = sorted(dsub)
    n = len(dsub[munis[0]])
    assert all(len(dsub[m]) == n for m in munis)
    ntr = n - N_TESTE
    orig = origens(n)
    params = dict(n_estimators=300, max_depth=3, learning_rate=0.05, subsample=0.8,
                  colsample_bytree=0.8, min_child_weight=3, random_state=42, n_jobs=1,
                  tree_method="hist")
    for h in range(1, H_MAX + 1):
        F, A = {}, {}
        for i_m, m in enumerate(munis):
            f, a = features(dsub[m], h, usar_clima)
            for j_m, mm in enumerate(munis):
                f[f"muni_{mm}"] = float(i_m == j_m)
            F[m], A[m] = f, a
        for k in range(0, len(orig), REFIT):
            o0 = orig[k]
            bloco = orig[k:k + REFIT]
            Xtr = pd.concat([F[m].loc[:o0 - h] for m in munis])
            ytr = np.concatenate([A[m][:o0 - h + 1] - (F[m]["ly_l0"].values[:o0 - h + 1] if delta else 0.0)
                                  for m in munis])
            ok = ~np.isnan(ytr)
            mod = xgb.XGBRegressor(**params).fit(Xtr[ok], ytr[ok])
            for m in munis:
                y = dsub[m]["y"].values
                idx = dsub[m].index
                for o in bloco:
                    alvo = o + h
                    if alvo < ntr or alvo > n - 1:
                        continue
                    base = F[m]["ly_l0"].values[o] if delta else 0.0
                    p = float(np.expm1(mod.predict(F[m].loc[[o]])[0] + base))
                    registra(saida, m, doenca, nome, h, idx, y, alvo, p)


# ----------------------------------------------------------------------- main
def main(filtro_doenca=None):
    series = carregar_series()
    sug = pd.read_csv(PROC / "ordem_diferenciacao_sugerida.csv").set_index(["municipio", "doenca"])
    doencas = [filtro_doenca] if filtro_doenca else ["dengue", "chikungunya", "zika"]
    for doenca in doencas:
        t0 = time.time()
        saida, ordens = [], []
        dsub = {m: d for (m, di), d in series.items() if di == doenca}
        for muni in sorted(dsub):
            d = dsub[muni]
            idx, y = d.index, d["y"].values
            ly = np.log1p(y)
            n = len(y)
            ntr = n - N_TESTE
            baselines(muni, doenca, idx, y, saida)
            F4 = fourier(idx)
            # clima defasado, padronizado com média/desvio do treino
            C = np.column_stack([pd.Series(d[c].values).shift(LAG_CLIMA).bfill().values
                                 for c in ["tempmed", "umidmed"]])
            mu, sd = C[:ntr].mean(0), C[:ntr].std(0)
            Xc = np.column_stack([F4, (C - mu) / sd])
            dd = int(sug.loc[(muni, doenca), "d"])
            o1 = sarimax_wf(muni, doenca, idx, y, ly, F4, dd, "SARIMAX_sazonal", saida)
            o2 = sarimax_wf(muni, doenca, idx, y, ly, Xc, dd, "SARIMAX_clima", saida)
            ordens += [dict(municipio=muni, doenca=doenca, modelo="SARIMAX_sazonal", ordem=str(o1)),
                       dict(municipio=muni, doenca=doenca, modelo="SARIMAX_clima", ordem=str(o2))]
            print(f"[{doenca}] {muni}: SARIMAX ordens {o1} / {o2}  ({time.time()-t0:.0f}s)", flush=True)
        xgb_wf(doenca, dsub, False, "XGBoost_nivel_sazonal", saida, delta=False)
        xgb_wf(doenca, dsub, True, "XGBoost_nivel_clima", saida, delta=False)
        xgb_wf(doenca, dsub, False, "XGBoost_delta_sazonal", saida, delta=True)
        xgb_wf(doenca, dsub, True, "XGBoost_delta_clima", saida, delta=True)
        pd.DataFrame(saida).to_csv(PARCIAL / f"previsoes_{doenca}.csv", index=False)
        pd.DataFrame(ordens).to_csv(PARCIAL / f"ordens_{doenca}.csv", index=False)
        print(f"[{doenca}] concluído em {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
