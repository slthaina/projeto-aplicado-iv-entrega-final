"""Gera painel/painel_arboviroses.html (página autônoma) a partir dos resultados em data/processed."""
import json
import sys
import numpy as np, pandas as pd
from series_utils import carregar_series, PROC, N_TESTE, RAIZ

if not (RAIZ / 'painel' / 'painel_template.html').exists():
    print('painel/painel_template.html não encontrado: painel não gerado (etapa opcional).')
    sys.exit(0)

S = carregar_series()
prev = pd.read_csv(PROC/'previsoes_walkforward.csv', parse_dates=['data_alvo'])
cp = pd.read_csv(PROC/'pontos_mudanca.csv', parse_dates=['data'])
at = pd.read_csv(PROC/'semanas_atipicas.csv', parse_dates=['data_alvo'])
stl = pd.read_csv(PROC/'decomposicao_stl_resumo.csv').set_index(['municipio','doenca'])
MODS = ['ingenuo','sazonal_ingenuo','SARIMAX_sazonal','SARIMAX_clima','XGBoost_delta_clima']
out = {}
for (m, d), df in S.items():
    n = len(df); idx = df.index; t0 = n - N_TESTE
    pos = {t: i for i, t in enumerate(idx)}
    r = dict(start=str(idx[0].date()), y=[int(round(v)) for v in df.y], t=[round(v, 1) for v in df.tempmed],
             u=[int(round(v)) for v in df.umidmed], t0=t0, cls=str(df.classificacao_serie.mode()[0]),
             fs=float(stl.loc[(m, d), 'forca_sazonalidade']), ft=float(stl.loc[(m, d), 'forca_tendencia']),
             pico=int(stl.loc[(m, d), 'semana_pico_sazonal']))
    r['cp'] = [pos[t] for t in cp[(cp.municipio == m) & (cp.doenca == d)].data if t in pos]
    r['a'] = [[pos[row.data_alvo], round(row.observado), round(row.previsto), round(row.z, 1), row.classe]
              for row in at[(at.municipio == m) & (at.doenca == d)].itertuples()]
    g = prev[(prev.municipio == m) & (prev.doenca == d)]
    f = {}
    for mod in MODS:
        f[mod] = {}
        for h in range(1, 5):
            s = g[(g.modelo == mod) & (g.h == h)].sort_values('data_alvo')
            assert len(s) == N_TESTE and s.data_alvo.iloc[0] == idx[t0]
            f[mod][h] = [int(round(v)) for v in s.previsto]
    r['f'] = f
    out[f'{d}|{m}'] = r
dados = json.dumps(out, separators=(',', ':'), ensure_ascii=False)

HTML = (RAIZ / 'painel' / 'painel_template.html').read_text(encoding='utf-8').replace('__DATA__', dados)
(RAIZ / 'painel' / 'painel_arboviroses.html').write_text(HTML, encoding='utf-8')
print(len(HTML)//1024, 'KB')
