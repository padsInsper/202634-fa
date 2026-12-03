"""Baixa os preços ajustados usados no notebook do Lab 5 e salva em precos.csv.

Rode da raiz do repositório:

    python complementar/lab05/baixar_precos.py

O notebook lê o CSV salvo, para que os resultados não mudem a cada execução.
"""
from pathlib import Path

import yfinance as yf

TICKERS = ["HGLG11.SA", "ITUB4.SA", "VALE3.SA", "ABEV3.SA", "WEGE3.SA", "EGIE3.SA",
           "RDOR3.SA", "AAPL", "^BVSP", "^GSPC", "BRL=X"]
INICIO, FIM = "2023-12-01", "2026-12-03"   # FIM é exclusivo no yfinance

precos = yf.download(TICKERS, start=INICIO, end=FIM, auto_adjust=True, progress=False)["Close"]

# Do SGS do Banco Central:
# - CDI diário (% ao dia, série 12): a taxa livre de risco do Sharpe
# - PTAX de venda (série 1): o câmbio do dia, fixado à tarde; o BRL=X do Yahoo
#   chega com um dia de defasagem em relação ao fechamento da B3
from bcb import sgs

bc = sgs.get({"CDI": 12, "PTAX": 1}, start=INICIO, end=FIM)
precos = precos.join(bc, how="left")

saida = Path(__file__).with_name("precos.csv")
precos.round(4).to_csv(saida)
print(f"{precos.shape[0]} datas x {precos.shape[1]} séries salvas em {saida}")
