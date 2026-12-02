# O clima já está deixando uma marca?

**Detectando mudanças na dinâmica temporal de arboviroses e sua associação com variáveis climáticas em municípios brasileiros**

Projeto Aplicado IV — Tecnologia em Ciência de Dados — 2026.2 · Autoria: Thainá Silva Leite

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/slthaina/projeto-aplicado-iv-entrega-final/blob/main/PROJETO_APLICADO_IV_ETAPA4_FINAL.ipynb)

| Entregável | Onde |
|---|---|
| Notebook do projeto (texto + código + resultados) | [`PROJETO_APLICADO_IV_ETAPA4_FINAL.ipynb`](./PROJETO_APLICADO_IV_ETAPA4_FINAL.ipynb) |
| Painel analítico (baixe e abra no navegador) | [Abrir o painel](https://slthaina.github.io/projeto-aplicado-iv-entrega-final/painel/painel_arboviroses.html) ([código](./painel/painel_arboviroses.html)) |
| Código do pipeline | [`src/`](./src) e [`run_all.py`](./run_all.py) |
| Vídeo de apresentação | [Assistir ao vídeo](https://slthaina.github.io/projeto-aplicado-iv-entrega-final/video/) ([MP4 no repositório](./video/Aedes_aegypti_e_arboviroses.mp4)) |

## Problema e objetivo

Dengue, chikungunya e zika têm forte componente sazonal ligado ao clima, mas não está claro se a dinâmica dessas doenças mudou ao longo dos anos nem quanto a variação climática local ajuda a explicá-la ou a prevê-la.

**Perguntas de pesquisa**

- **RQ1:** os municípios apresentam mudanças no início, na duração ou na intensidade das temporadas?
- **RQ2:** essas mudanças se associam à variação das condições climáticas locais?

**Objetivo:** desenvolver um produto analítico, baseado em séries temporais, que caracterize mudanças na dinâmica sazonal das arboviroses e investigue sua associação com o clima. O estudo é observacional: associação não demonstra causalidade.

## Dados

- **Epidemiológicos e climáticos:** InfoDengue (via API do Mosqlimate), séries semanais de 2010 a 2024.
- **Recorte:** 5 municípios (um por região) × 3 doenças. Brasília (DF), Manaus (AM), Porto Alegre (RS), Recife (PE) e São Paulo (SP); dengue, chikungunya e zika.
- **Volume:** 45 arquivos brutos (5 × 3 × 3 janelas), já incluídos em `data/raw/` (cerca de 13 MB no total em `data/`, dentro do limite do GitHub).
- **Cuidados com a qualidade:** chikungunya e zika só são usadas a partir de 2015 (sem circulação relevante antes); a série de zika termina na SE 7/2024; semanas ausentes não viram zero; o clima do InfoDengue não tem precipitação e `tempmin` é suspeita, então só `tempmed` e `umidmed` são usadas. Detalhes na seção de EDA do notebook.

## Metodologia

1. **Coleta, validação e integração** das bases epidemiológicas e climáticas.
2. **Análise exploratória e sazonalidade:** indicadores de início, pico e duração das temporadas.
3. **Decomposição STL** (robusta, período de 52 semanas, sobre `log1p(casos)`), com força de tendência e de sazonalidade.
4. **Testes de estacionariedade ADF e KPSS** em cinco transformações de cada série, com conclusão combinada e ordem de diferenciação sugerida.
5. **Pontos de mudança** (STL + PELT) por município e doença, com análise de sensibilidade à penalidade.
6. **Modelos base:** ingênuo, sazonal ingênuo e média móvel de 4 semanas.
7. **Modelos propostos:** SARIMAX (erros ARIMA + harmônicos de Fourier, com e sem clima) e XGBoost (alvo em nível e em incremento, com e sem clima).
8. **Avaliação:** validação *walk-forward* nas últimas 104 semanas de cada série, previsões de 1 a 4 semanas à frente, MAE, RMSE, sMAPE e MAE relativa ao modelo ingênuo.
9. **Semanas atípicas** a partir dos erros de previsão (escore robusto).

## Principais resultados

**MAE relativa ao modelo ingênuo** (mediana dos 5 municípios; abaixo de 1 = melhor que o ingênuo). Tabela completa nos horizontes 1 a 4 no notebook.

| Modelo | Dengue h=1 | Dengue h=4 | Chik. h=1 | Chik. h=4 | Zika h=1 | Zika h=4 |
|---|---|---|---|---|---|---|
| Ingênuo (base) | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| Sazonal ingênuo (base) | 3,54 | 1,42 | 1,76 | 1,09 | 1,72 | 1,59 |
| Média móvel 4 sem. (base) | 1,86 | 1,25 | 1,05 | 1,08 | 0,91 | 0,90 |
| SARIMAX (sazonal) | 1,01 | 0,92 | 0,96 | 0,94 | 0,88 | 0,92 |
| SARIMAX (+ clima) | 1,03 | 0,92 | 0,96 | 0,94 | 0,90 | 0,93 |
| XGBoost nível (sazonal) | 1,10 | 1,12 | 0,94 | 0,88 | 0,88 | 0,94 |
| XGBoost nível (+ clima) | 1,13 | 1,10 | 0,96 | 0,86 | 0,89 | 0,93 |
| XGBoost delta (sazonal) | 1,01 | 1,00 | 0,91 | 0,88 | 0,90 | 0,92 |
| XGBoost delta (+ clima) | 0,98 | 0,98 | 0,93 | 0,91 | 0,92 | 0,97 |

- **Decomposição:** a sazonalidade da dengue é forte em Brasília, São Paulo e Porto Alegre (Fs entre 0,58 e 0,66) e fraca em Manaus (0,23). A tendência (mudanças de nível entre anos) pesa muito na dengue (Ft entre 0,71 e 0,74 nesses três municípios).
- **Estacionariedade:** em `log1p`, 7 das 15 séries são estacionárias, 6 inconclusivas e 2 não estacionárias; com uma diferença simples, as 15 são estacionárias.
- **Pontos de mudança:** coincidem sobretudo com a entrada e a saída de anos epidêmicos e variam muito com a penalidade. Não respondem à RQ1 sozinhos e não devem ser lidos como efeito do clima.
- **Modelos:** o ingênuo é uma referência forte. SARIMAX e XGBoost delta superam o ingênuo (RMSE) em 41 ou 42 das 60 combinações série × horizonte, com ganhos modestos (em geral, 0% a 15% na MAE). Nenhum modelo domina.
- **Clima:** temperatura e umidade defasadas não trouxeram ganho consistente de previsão (razão mediana de RMSE de 1,005 no SARIMAX). Isso **não** indica que o clima seja irrelevante: os dados climáticos têm limitações importantes (ver abaixo).
- **Semanas atípicas:** 11 na dengue, 2 na chikungunya e 3 no zika; várias caem na virada do ano epidemiológico, e os dados não permitem separar surto real de efeito de notificação.

## Painel analítico

Página única, sem instalação nem internet: baixe `painel/painel_arboviroses.html` e abra no navegador. Permite escolher município e doença (RF1, RF2), ver a série histórica (RF3), os pontos de mudança (RF4), temperatura e umidade (RF5), as previsões de 1 a 4 semanas no período de teste, com escolha de modelos e erro de cada um (RF6), e as semanas atípicas (RF7). As previsões são as do período de teste já calculado; o painel não prevê semanas futuras. Para regenerá-lo: `python src/gerar_painel.py`.

## Como reproduzir

**Opção 1: só o notebook** (usa os resultados já gerados em ``):

```bash
git clone https://github.com/slthaina/projeto-aplicado-iv.git
cd projeto-aplicado-iv
pip install -r requirements.txt
jupyter notebook PROJETO_APLICADO_IV_ETAPA4_FINAL.ipynb
```

No Google Colab, basta abrir pelo botão acima; a primeira célula clona o repositório.

**Opção 2: refazer todo o pipeline a partir dos dados brutos** (cerca de 3 minutos em um núcleo):

```bash
python run_all.py               # Etapas 3 e 4
python run_all.py --so-etapa4   # só decomposição, testes, modelos e avaliação
python run_all.py --coletar     # também refaz a coleta na API (precisa de internet)
```

A reexecução completa foi testada e regenera os 17 CSVs de `data/processed/` idênticos aos versionados. Os modelos usam `random_state = 42`.

## Estrutura do repositório

```
├── PROJETO_APLICADO_IV_ETAPA4_FINAL.ipynb   # notebook principal (texto, código e resultados)
├── requirements.txt
├── config.py                      # municípios, doenças, janelas
├── run_all.py                     # executa o pipeline completo
├── src/                           # scripts das Etapas 3 e 4
├── painel/                        # painel analítico (HTML autônomo) e seu modelo
├── data/raw/epidemio/             # dados brutos (InfoDengue)
├── data/processed/                # bases integradas e resultados em CSV
├── outputs/                       # logs, validação e figuras (outputs/etapa4/)
├── video/                         # vídeo de apresentação (MP4)
├── figuras/                       # diagrama da solução
└── historico/                     # notebook da Etapa 3, preservado
```

## Limitações

- Um único período de teste (104 semanas, que inclui o pico recorde de dengue de 2024) e só cinco municípios: diferenças pequenas entre modelos não são conclusivas. Não há intervalos de previsão nem teste formal de diferença de acurácia.
- A variante XGBoost delta foi criada depois de observar a falha da variante de nível no teste, então essa escolha não é independente do teste.
- Hiperparâmetros fixos, sem ajuste fino.
- Clima: só `tempmed` e `umidmed`, uma única defasagem, lacunas preenchidas pela climatologia semanal, sem precipitação e **sem validação com o INMET** (não realizada).
- Séries esparsas (chikungunya e zika em Porto Alegre) e zika truncada em fevereiro de 2024.

## Melhorias futuras

Validar e complementar o clima com o INMET (incluindo precipitação e mais defasagens), escolher variantes de modelo em uma janela de validação separada do teste, ajustar hiperparâmetros, produzir intervalos de previsão, ampliar o número de municípios e estender a série para 2025–2026.

## Autoria

**Thainá Silva Leite**, projeto desenvolvido para a disciplina Projeto Aplicado IV — Tecnologia em Ciência de Dados — 2026.2. Professor: Gustavo Scalabrini Sampaio.
