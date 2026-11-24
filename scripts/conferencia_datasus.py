"""Conferência dos dois achados da base nos arquivos originais do DATASUS.

Plano e critérios (C1 a C4) em HIPOTESES.md, escritos em 24/11/2026 antes de baixar os arquivos.

Uso: python -I scripts/conferencia_datasus.py <raiz> <saída>

Lê <raiz>/data/raw/datasus/VIOLBR??.dbc, baixados de
ftp://ftp.datasus.gov.br/dissemin/publicos/SINAN/DADOS/FINAIS/ (2011 a 2024) e .../PRELIM/ (2025),
e <raiz>/data/raw/sinan_violencia_mulher.parquet (consolidação do projeto Flor de Aço).
Precisa do pacote datasus-dbc. Não usa nenhum outro script do repositório.
"""
import glob
import hashlib
import os
import struct
import sys
import time

import datasus_dbc
import numpy as np
import pandas as pd

CAMPOS = ['DT_NOTIFIC', 'DT_OCOR', 'DT_DIGITA', 'SG_UF_NOT', 'SG_UF', 'CS_SEXO', 'LES_AUTOP', 'ID_UNIDADE']
RAZAO_LACUNA = 0.15            # o limiar do método (PAR['razaoLacuna'] em painel.py)
REF_SEMANAS = 8                # mesmos dias da semana anteriores, fora de lacuna
LACUNAS_2022 = list(pd.date_range('2022-09-01', '2022-09-10')) + list(pd.date_range('2022-11-01', '2022-11-10'))
DIA_2020 = pd.Timestamp('2020-10-30')
INI, FIM = pd.Timestamp('2011-01-01'), pd.Timestamp('2025-12-31')
DIAS = pd.date_range(INI, FIM)
SEMANA = ['seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom']
UF = {'11': 'RO', '12': 'AC', '13': 'AM', '14': 'RR', '15': 'PA', '16': 'AP', '17': 'TO', '21': 'MA', '22': 'PI', '23': 'CE',
      '24': 'RN', '25': 'PB', '26': 'PE', '27': 'AL', '28': 'SE', '29': 'BA', '31': 'MG', '32': 'ES', '33': 'RJ', '35': 'SP',
      '41': 'PR', '42': 'SC', '43': 'RS', '50': 'MS', '51': 'MT', '52': 'GO', '53': 'DF'}


def lerDbc(caminho):
    """Descomprime o .dbc e devolve os campos de interesse, sem os registros marcados como apagados."""
    conteudo = open(caminho, 'rb').read()
    bruto = datasus_dbc.decompress_bytes(conteudo)
    n, tamCab, tamReg = struct.unpack('<IHH', bruto[4:12])
    campos, pos, desloc = {}, 32, 1
    while bruto[pos] != 0x0D:
        nome = bruto[pos:pos + 11].split(b'\x00')[0].decode('ascii')
        campos[nome] = (desloc, bruto[pos + 16])
        desloc += bruto[pos + 16]
        pos += 32
    assert desloc == tamReg and len(bruto) - tamCab - n * tamReg in (0, 1), 'estrutura inesperada do DBF'
    usar = [k for k in CAMPOS if k in campos]
    tipo = np.dtype({'names': ['_apagado'] + usar, 'formats': ['S1'] + [f'S{campos[k][1]}' for k in usar],
                     'offsets': [0] + [campos[k][0] for k in usar], 'itemsize': tamReg})
    reg = np.frombuffer(bruto, dtype=tipo, count=n, offset=tamCab)
    d = pd.DataFrame({k: reg[k].astype('U').copy() for k in usar})
    apagado = reg['_apagado'] == b'*'
    info = {'arquivo': os.path.basename(caminho), 'bytes': len(conteudo),
            'data_no_servidor': time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(caminho))),
            'sha256': hashlib.sha256(conteudo).hexdigest(), 'registros': n, 'apagados': int(apagado.sum()),
            'campos': len(campos), 'tem_DT_DIGITA': 'DT_DIGITA' in campos, 'tem_ID_UNIDADE': 'ID_UNIDADE' in campos}
    d = d[~apagado].copy()
    d['arquivo'] = info['arquivo']
    return d, info


def diaria(datas):
    """Contagem por dia no calendário DIAS."""
    c = datas.dropna().value_counts()
    return c.reindex(DIAS, fill_value=0).to_numpy(float)


def regraLacuna(x):
    """Referência = mediana dos 8 mesmos dias da semana anteriores que não são lacuna; lacuna = até 15% dela."""
    T = len(x)
    ref = np.full(T, np.nan)
    lac = np.zeros(T, bool)
    for t in range(T):
        ant, k = [], 1
        while len(ant) < REF_SEMANAS and t - 7 * k >= 0 and k <= 26:
            if not lac[t - 7 * k]:
                ant.append(x[t - 7 * k])
            k += 1
        if len(ant) == REF_SEMANAS:
            ref[t] = np.median(ant)
            lac[t] = ref[t] >= 20 and x[t] <= RAZAO_LACUNA * ref[t]
    return ref, lac


def main():
    raiz, saida = sys.argv[1], sys.argv[2]
    os.makedirs(saida, exist_ok=True)
    partes, infos = [], []
    for caminho in sorted(glob.glob(f'{raiz}/data/raw/datasus/VIOLBR??.dbc')):
        d, info = lerDbc(caminho)
        partes.append(d)
        infos.append(info)
        print(f"lido {info['arquivo']}: {info['registros']} registros, {info['apagados']} apagados", flush=True)
    d = pd.concat(partes, ignore_index=True)
    for origem, destino in [('DT_NOTIFIC', 'notif'), ('DT_OCOR', 'ocor'), ('DT_DIGITA', 'digita')]:
        d[destino] = pd.to_datetime(d[origem], format='%Y%m%d', errors='coerce')
    d['mulher'] = (d['CS_SEXO'] == 'F') & (d['LES_AUTOP'] != '1')     # o filtro da consolidação
    pd.DataFrame(infos).to_csv(f'{saida}/arquivos.csv', index=False)

    b = pd.read_parquet(f'{raiz}/data/raw/sinan_violencia_mulher.parquet',
                        columns=['DT_NOTIFICACAO', 'DT_OCORRENCIA', '_ARQUIVO_ORIGEM', 'COD_MUNICIPIO_RESID'])
    b['notif'] = pd.to_datetime(b['DT_NOTIFICACAO'], errors='coerce')
    b['ocor'] = pd.to_datetime(b['DT_OCORRENCIA'], errors='coerce')
    b['sp'] = b['COD_MUNICIPIO_RESID'].astype(str).str[:2] == '35'

    # ------------------------------------------------------------------ C3: a consolidação e os arquivos atuais
    print('\n== C3. A consolidação corresponde aos arquivos atuais?')
    c3 = pd.DataFrame({'datasus_registros': d.groupby('arquivo').size(),
                       'datasus_mulheres_sem_autoprovocada': d[d['mulher']].groupby('arquivo').size(),
                       'consolidacao': b.groupby('_ARQUIVO_ORIGEM').size()}).dropna(subset=['datasus_registros'])
    c3['diferenca'] = c3['consolidacao'] - c3['datasus_mulheres_sem_autoprovocada']
    c3['diferenca_pct'] = (100 * c3['diferenca'] / c3['datasus_mulheres_sem_autoprovocada']).round(2)
    c3.astype({k: int for k in c3.columns[:4]}).to_csv(f'{saida}/c3_contagens_por_arquivo.csv')
    print(c3.astype({k: int for k in c3.columns[:4]}).to_string())
    nos15 = b['_ARQUIVO_ORIGEM'].isin(c3.index)
    xD, xB = diaria(d.loc[d['mulher'], 'notif']), diaria(b.loc[nos15, 'notif'])
    ate24 = DIAS <= pd.Timestamp('2024-12-31')
    print(f"dias de 2011 a 2024 com a mesma contagem nas duas: {(xD[ate24] == xB[ate24]).mean():.1%}; "
          f"correlação diária: {np.corrcoef(xD[ate24], xB[ate24])[0, 1]:.4f}; "
          f"maior diferença absoluta num dia: {np.abs(xD[ate24] - xB[ate24]).max():.0f}")

    # ------------------------------------------------------------------ C1: lacunas de datas
    print('\n== C1. Lacunas de 2022 (e 30/10/2020)')
    sp = d['SG_UF'] == '35'
    series = {
        ('Brasil', 'datasus_todos'): diaria(d['notif']),
        ('Brasil', 'datasus_mulheres'): xD,
        ('Brasil', 'consolidacao'): xB,
        ('SP (residência)', 'datasus_todos'): diaria(d.loc[sp, 'notif']),
        ('SP (residência)', 'datasus_mulheres'): diaria(d.loc[sp & d['mulher'], 'notif']),
        ('SP (residência)', 'consolidacao'): diaria(b.loc[nos15 & b['sp'], 'notif']),
    }
    regra = {k: regraLacuna(x) for k, x in series.items()}
    linhas = []
    for unidade in ('Brasil', 'SP (residência)'):
        for dia in LACUNAS_2022 + [DIA_2020]:
            t = (dia - INI).days
            linha = {'unidade': unidade, 'data': dia.date(), 'dia_semana': SEMANA[dia.dayofweek]}
            for fonte in ('datasus_todos', 'datasus_mulheres', 'consolidacao'):
                x, (ref, _) = series[(unidade, fonte)], regra[(unidade, fonte)]
                linha[fonte] = int(x[t])
                linha[f'ref_{fonte}'] = ref[t]
                linha[f'razao_{fonte}'] = round(x[t] / ref[t], 3)
            linhas.append(linha)
    c1 = pd.DataFrame(linhas)
    c1.to_csv(f'{saida}/c1_lacunas.csv', index=False)
    print(c1.to_string(index=False))
    r = c1[(c1['unidade'] == 'Brasil') & (c1['data'] != DIA_2020.date())]['razao_datasus_todos']
    veredito = 'ESTÁ NA FONTE' if (r <= RAZAO_LACUNA).all() else 'É DA CONSOLIDAÇÃO' if (r >= 0.5).all() else 'PARCIAL'
    print(f"\nC1, 20 dias de 2022, Brasil, todos os registros do DATASUS: razão de {r.min():.3f} a {r.max():.3f} -> {veredito}")
    for unidade in ('Brasil', 'SP (residência)'):
        q = c1[(c1['unidade'] == unidade) & (c1['data'] == DIA_2020.date())].iloc[0]
        print(f"C1, 30/10/2020, {unidade}: DATASUS {q['datasus_todos']} (razão {q['razao_datasus_todos']}), "
              f"consolidação {q['consolidacao']} (razão {q['razao_consolidacao']})")

    # De onde vêm os registros que existem nos dias de lacuna. Acrescentado depois de ver que, no país,
    # os 20 dias não estão vazios (têm de 1% a 4% da referência).
    t20, t30 = [(x - INI).days for x in LACUNAS_2022], (DIA_2020 - INI).days
    linhas = []
    for cod, sigla in UF.items():
        x = diaria(d.loc[d['SG_UF_NOT'] == cod, 'notif'])
        ref = regraLacuna(x)[0]
        linhas.append({'uf_notificacao': sigla, 'registros_20_dias_2022': int(x[t20].sum()),
                       'residentes_na_uf_20_dias_2022': int((d.loc[d['notif'].isin(LACUNAS_2022), 'SG_UF'] == cod).sum()),
                       'referencia_20_dias': ref[t20].sum(),
                       'razao_20_dias': round(x[t20].sum() / ref[t20].sum(), 3), 'registros_30_10_2020': int(x[t30]),
                       'referencia_30_10_2020': ref[t30], 'razao_30_10_2020': round(x[t30] / ref[t30], 3) if ref[t30] > 0 else np.nan})
    porUf = pd.DataFrame(linhas)
    porUf.to_csv(f'{saida}/c1_lacunas_por_uf.csv', index=False)
    com = porUf[porUf['registros_20_dias_2022'] > 0]
    print(f"\nRegistros do DATASUS nos 20 dias de 2022, por UF de notificação: {int(porUf['registros_20_dias_2022'].sum())} no total; "
          f"UFs com algum registro: {dict(zip(com['uf_notificacao'], com['registros_20_dias_2022']))} "
          f"(razão para a referência: {dict(zip(com['uf_notificacao'], com['razao_20_dias']))}); UFs com zero: {int((porUf['registros_20_dias_2022'] == 0).sum())}")
    res = porUf[porUf['residentes_na_uf_20_dias_2022'] > 0]
    print(f"Os mesmos registros, por UF de residência: {dict(zip(res['uf_notificacao'], res['residentes_na_uf_20_dias_2022']))}")
    print('30/10/2020, por UF de notificação (razão para a referência, ordem crescente):')
    print('  ' + ', '.join(f"{a} {b:.2f}" for a, b in porUf.sort_values('razao_30_10_2020')[['uf_notificacao', 'razao_30_10_2020']].itertuples(index=False)))

    # outros dias de lacuna na fonte, 2011 a 2024 (descritivo)
    lista = []
    for (unidade, fonte), (ref, lac) in regra.items():
        for t in np.flatnonzero(lac & ate24):
            lista.append({'unidade': unidade, 'fonte': fonte, 'data': DIAS[t].date(), 'dia_semana': SEMANA[DIAS[t].dayofweek],
                          'contagem': int(series[(unidade, fonte)][t]), 'referencia': ref[t]})
    lista = pd.DataFrame(lista)
    lista.to_csv(f'{saida}/c1_dias_de_lacuna_2011_2024.csv', index=False)
    print('\nDias com até 15% da referência, 2011 a 2024, por série:')
    for (unidade, fonte), g in lista.groupby(['unidade', 'fonte'], sort=False):
        dias = pd.to_datetime(g['data'])
        fora = dias[~dias.isin(LACUNAS_2022 + [DIA_2020])]
        print(f"  {unidade}, {fonte}: {len(g)} dias; fora dos 21 já conhecidos: {[str(x.date()) for x in fora]}")

    # ------------------------------------------------------------------ C2: datas antes de 2016
    print('\n== C2. Data de ocorrência igual à de notificação, por arquivo')
    linhas = []
    for arq, g in d.groupby('arquivo'):
        linha = {'arquivo': arq}
        for nome, h in [('datasus_todos', g), ('datasus_mulheres', g[g['mulher']]), ('consolidacao', b[b['_ARQUIVO_ORIGEM'] == arq])]:
            v = h.dropna(subset=['notif', 'ocor'])
            linha[f'n_{nome}'] = len(v)
            linha[f'sem_data_ocor_{nome}'] = round(h['ocor'].isna().mean(), 4)
            linha[f'iguais_{nome}'] = round((v['ocor'] == v['notif']).mean(), 4)
            linha[f'ocor_antes_{nome}'] = round((v['ocor'] < v['notif']).mean(), 4)
            linha[f'ocor_depois_{nome}'] = round((v['ocor'] > v['notif']).mean(), 4)
        linhas.append(linha)
    c2 = pd.DataFrame(linhas)
    c2.to_csv(f'{saida}/c2_datas_por_arquivo.csv', index=False)
    print(c2[['arquivo', 'n_datasus_todos', 'iguais_datasus_todos', 'ocor_antes_datasus_todos', 'sem_data_ocor_datasus_todos',
              'iguais_datasus_mulheres', 'n_consolidacao', 'iguais_consolidacao', 'sem_data_ocor_consolidacao']].to_string(index=False))
    ano = c2['arquivo'].str[6:8].astype(int)
    antes, depois = c2.loc[ano <= 15, 'iguais_datasus_todos'], c2.loc[ano >= 16, 'iguais_datasus_todos']
    if (antes >= 0.99).all() and (depois < 0.70).all():
        veredito = 'ESTÁ NA FONTE'
    elif (antes < 0.70).all():
        veredito = 'É DA CONSOLIDAÇÃO'
    else:
        veredito = 'NENHUM DOS DOIS CRITÉRIOS (ver a tabela)'
    print(f"\nC2, DATASUS, todos os registros: iguais em 2011-2015 de {antes.min():.1%} a {antes.max():.1%}; "
          f"de 2016 em diante de {depois.min():.1%} a {depois.max():.1%} -> {veredito}")

    # ------------------------------------------------------------------ C4: campos que a consolidação não traz
    print('\n== C4. Unidade notificadora e data de digitação nos arquivos originais')
    linhas = []
    for arq, g in d.groupby('arquivo'):
        v = g.dropna(subset=['notif', 'digita'])
        atraso = (v['digita'] - v['notif']).dt.days
        linhas.append({'arquivo': arq, 'tem_unidade_notificadora': 'ID_UNIDADE' in g.columns and g['ID_UNIDADE'].notna().any(),
                       'data_digitacao_preenchida': round(g['digita'].notna().mean(), 4),
                       'digitacao_menos_notificacao_mediana_dias': atraso.median(),
                       'digitacao_ate_7_dias': round((atraso <= 7).mean(), 4), 'digitacao_ate_30_dias': round((atraso <= 30).mean(), 4),
                       'digitacao_antes_da_notificacao': round((atraso < 0).mean(), 4)})
    c4 = pd.DataFrame(linhas)
    c4.to_csv(f'{saida}/c4_campos.csv', index=False)
    print(c4.to_string(index=False))


if __name__ == '__main__':
    main()
