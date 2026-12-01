"""Reexecuta o pipeline do projeto a partir dos dados brutos em data/raw.

Uso (a partir de qualquer pasta):
    python arquivos_projeto/run_all.py               # Etapas 3 e 4 (sem coletar dados novamente)
    python arquivos_projeto/run_all.py --so-etapa4   # só decomposição, modelos, avaliação e painel
    python arquivos_projeto/run_all.py --coletar     # inclui a coleta na API do InfoDengue (precisa de internet)

Os scripts da Etapa 3 usam caminhos relativos e por isso são executados com a pasta
arquivos_projeto como diretório de trabalho. Tempo total: alguns minutos em um único núcleo.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
SRC = RAIZ / "src"

COLETA = [("coletar_epidemio.py", [])]
ETAPA3 = [("validar_epidemio.py", []), ("integrar_bases.py", []), ("analise_sazonalidade.py", []),
          ("calcular_indicadores.py", []), ("analisar_lags_climaticos.py", [])]
ETAPA4 = [("decomposicao_estacionariedade.py", []), ("detectar_changepoint_v2.py", []),
          ("modelos.py", ["dengue"]), ("modelos.py", ["chikungunya"]), ("modelos.py", ["zika"]),
          ("avaliar_modelos.py", []), ("semanas_atipicas.py", []), ("gerar_painel.py", [])]


def rodar(script, args):
    t0 = time.time()
    print(f"\n>>> {script} {' '.join(args)}", flush=True)
    r = subprocess.run([sys.executable, str(SRC / script), *args], cwd=RAIZ)
    if r.returncode != 0:
        sys.exit(f"Falha em {script} (código {r.returncode}).")
    print(f"<<< {script} concluído em {time.time() - t0:.0f}s", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--coletar", action="store_true", help="coleta novamente os dados na API do InfoDengue")
    ap.add_argument("--so-etapa4", action="store_true", help="pula os scripts da Etapa 3")
    a = ap.parse_args()
    passos = (COLETA if a.coletar else []) + ([] if a.so_etapa4 else ETAPA3) + ETAPA4
    t0 = time.time()
    for script, args in passos:
        rodar(script, args)
    print(f"\nPipeline concluído em {time.time() - t0:.0f}s.")


if __name__ == "__main__":
    main()
