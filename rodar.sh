#!/bin/bash
set -e
cd "$(dirname "$0")/notebooks"
for nb in ${@:-07_contrafactual_pandemia 08_futebol 09_comparacao_detectores 10_estratos_hora 11_futebol_odds 12_cobertura_intervalos 13_torneios}; do
  echo "Rodando $nb"
  jupyter nbconvert --to notebook --execute --inplace "$nb.ipynb" --ExecutePreprocessor.timeout=-1
done
ls ../resultados
