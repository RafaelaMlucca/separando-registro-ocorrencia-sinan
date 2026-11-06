#!/bin/bash
set -e
cd "$(dirname "$0")/notebooks"
for nb in ${@:-01_dados_qualidade 02_calendario 03_deteccao_anomalias 04_pandemia 05_copa}; do
  echo "Rodando $nb"
  jupyter nbconvert --to notebook --execute --inplace "$nb.ipynb" --ExecutePreprocessor.timeout=-1
done
