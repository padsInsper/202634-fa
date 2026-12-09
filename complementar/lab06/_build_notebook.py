"""Monta complementar/lab06-pares-var.ipynb (sem executar).

    python complementar/lab06/_build_notebook.py
    cd complementar && jupyter nbconvert --to notebook --execute --inplace lab06-pares-var.ipynb
"""
from pathlib import Path

import nbformat as nbf

C = []


def md(s):
    C.append(nbf.v4.new_markdown_cell(s.strip("\n")))


def code(s):
    C.append(nbf.v4.new_code_cell(s.strip("\n")))


md(r"""
# Lab 6: pares e VAR com dados reais

**Financial Analytics, PADS Insper.** Notebook do último lab. [![Abrir no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/padsInsper/202634-fa/blob/main/complementar/lab06-pares-var.ipynb)

O mesmo roteiro dos [slides](https://padsinsper.github.io/202634-fa/slides/lab06/lab06-topicos-avancados.html) e da [página interativa](https://padsinsper.github.io/202634-fa/labs/lab06-topicos-avancados.html), em Python:

1. Regressão espúria
2. VAR com IPCA, Selic e dólar: Granger e resposta ao impulso
3. Cointegração e pair trading com ações da B3
4. Varredura de pares e testes múltiplos
5. Overfitting de backtest
6. **Exercício**: caça aos pares

As células marcadas com **Sua vez** são para você mexer. Finalidade didática, não é recomendação de investimento.
""")

code(r"""
import itertools
import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.api import VAR
from statsmodels.tsa.stattools import adfuller, coint

warnings.filterwarnings("ignore")
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.3})
VERMELHO, CINZA, TURQUESA, ROXO, AZUL, LARANJA = "#E50505", "#5B5B5B", "#3ACC9F", "#730D9F", "#1F6FD0", "#E07B00"

# Rodando de dentro de complementar/, lê a cópia local; em outro lugar (Colab), baixa do site.
SITE = "https://padsinsper.github.io/202634-fa/complementar/lab06/"


def ler(nome, **kw):
    local = Path("lab06") / nome
    return pd.read_csv(local if local.exists() else SITE + nome, **kw)


precos = ler("precos_b3.csv", index_col=0, parse_dates=True)
macro = ler("macro.csv", index_col=0, parse_dates=True)
lp = np.log(precos)
print(precos.shape, precos.index.min().date(), "a", precos.index.max().date())
print(sorted(c for c in precos.columns if c != "IBOV"))
""")

md(r"""
## 1. Regressão espúria

Duas caminhadas aleatórias **independentes**. A regressão de uma na outra deveria dar inclinação "não significativa" em 95% das vezes.
""")

code(r"""
rng = np.random.default_rng(11)
n = 250


def t_inclinacao(x, y):
    m = sm.OLS(y, sm.add_constant(x)).fit()
    return m.tvalues[1], m.rsquared


x, y = rng.normal(size=n).cumsum(), rng.normal(size=n).cumsum()
t, r2 = t_inclinacao(x, y)
print(f"um par: R² = {r2:.2f}, t = {t:.1f}")

ts = np.array([t_inclinacao(rng.normal(size=n).cumsum(), rng.normal(size=n).cumsum())[0] for _ in range(500)])
print(f"em 500 pares independentes, {np.mean(np.abs(ts) > 1.96):.0%} têm |t| > 1,96 (deveriam ser 5%)")

# com as diferenças (os "retornos"), o problema some
td = np.array([t_inclinacao(np.diff(rng.normal(size=n).cumsum()), np.diff(rng.normal(size=n).cumsum()))[0] for _ in range(500)])
print(f"nas diferenças: {np.mean(np.abs(td) > 1.96):.0%}")
""")

md(r"""
## 2. VAR: IPCA, Selic e dólar

Séries mensais do Banco Central (SGS): IPCA do mês (433), Selic (4189, usamos a variação) e dólar (3698, média do mês, usamos a variação em %). A **ordem das colunas é a ordem de Cholesky**: da variável mais lenta para a mais rápida.
""")

code(r"""
v = pd.DataFrame({
    "ipca": macro["ipca"],
    "dselic": macro["selic"].diff(),
    "cambio": 100 * np.log(macro["cambio"]).diff(),
}).dropna().loc["2010":]

print(VAR(v).select_order(12).summary())
res = VAR(v).fit(maxlags=12, ic="aic")
print("ordem escolhida pelo AIC:", res.k_ar)
""")

code(r"""
for causa, efeito in [("cambio", "ipca"), ("ipca", "cambio"), ("dselic", "ipca")]:
    g = res.test_causality(efeito, [causa], kind="f")
    print(f"{causa:>7} → {efeito:<7} F = {g.test_statistic:5.2f}  valor-p = {g.pvalue:.3f}")
""")

code(r"""
irf = res.irf(12)
irf.plot(orth=True, impulse="cambio", response="ipca", signif=0.10, figsize=(8, 3.5))
plt.suptitle("Resposta do IPCA a um choque de 1 desvio padrão no dólar (intervalo de 90%)", y=1.02)
plt.show()
print("acumulado em 12 meses (p.p.):", irf.orth_irfs[:, 0, 2].sum().round(3))
""")

md(r"""
**Sua vez.** A ordem de Cholesky é uma hipótese. Coloque o dólar **primeiro** (`v[["cambio", "ipca", "dselic"]]`), reestime e compare a resposta do IPCA no mês 0 e o acumulado em 12 meses. O que muda, e por quê?
""")

code(r"""
# Sua vez: reestime com outra ordem de colunas e compare
res2 = VAR(v[["cambio", "ipca", "dselic"]]).fit(maxlags=12, ic="aic")
irf2 = res2.irf(12)
print("ordem original, mês 0:", irf.orth_irfs[0, 0, 2].round(3), " acumulado:", irf.orth_irfs[:, 0, 2].sum().round(3))
print("dólar primeiro, mês 0:", irf2.orth_irfs[0, 1, 0].round(3), " acumulado:", irf2.orth_irfs[:, 1, 0].sum().round(3))
""")

md(r"""
## 3. Cointegração e pair trading

Duas funções fazem todo o trabalho:

- `testar_par`: Engle-Granger na janela de **formação** (θ, ADF do spread e valor-p);
- `backtest`: as regras de z-score **depois** da formação, sem reestimar nada. Depois de um stop, só volta a operar quando o z retorna para dentro das bandas.
""")

code(r"""
FORMACAO = ("2023-07-01", "2025-06-30")
NEGOCIACAO = ("2025-07-01", str(precos.index.max().date()))


def testar_par(a, b, formacao=FORMACAO):
    f = lp.loc[formacao[0]:formacao[1], [a, b]].dropna()
    m = sm.OLS(f[a], sm.add_constant(f[b])).fit()
    th, c = m.params[b], m.params["const"]
    spread = f[a] - th * f[b] - c
    return dict(par=f"{a} × {b}", theta=th, const=c, media=spread.mean(), dp=spread.std(),
                adf=adfuller(spread, maxlag=1, autolag=None)[0], p_coint=coint(f[a], f[b])[1],
                corr_niveis=f.corr().iloc[0, 1], corr_retornos=f.diff().corr().iloc[0, 1])


def backtest(a, b, t, negociacao=NEGOCIACAO, entrada=2.0, saida=0.5, stop=3.5):
    d = lp.loc[negociacao[0]:negociacao[1], [a, b]].dropna()
    z = (d[a] - t["theta"] * d[b] - t["const"] - t["media"]) / t["dp"]
    pos, bloq, posicoes = 0, False, []
    for zz in z:
        if bloq and abs(zz) < entrada:
            bloq = False
        if pos == 0 and not bloq:
            pos = -1 if zz > entrada else (1 if zz < -entrada else 0)
        elif pos != 0 and abs(zz) < saida:
            pos = 0
        elif pos != 0 and abs(zz) > stop:
            pos, bloq = 0, True
        posicoes.append(pos)
    pos = pd.Series(posicoes, index=z.index)
    # a posição decidida no fechamento de t rende de t para t + 1
    ret = pos.shift(1).fillna(0) * (d[a].diff() - t["theta"] * d[b].diff()).fillna(0)
    return pd.DataFrame({"z": z, "pos": pos, "resultado": 100 * ret.cumsum()})


t = testar_par("VALE3", "BRAP4")
pd.Series(t).drop(["const", "media", "dp"])
""")

code(r"""
bt = backtest("VALE3", "BRAP4", t)
fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True, gridspec_kw={"height_ratios": [2, 1]})
a1.plot(bt.index, bt["z"], color=ROXO)
for v_, c_ in [(2, VERMELHO), (-2, VERMELHO), (0.5, TURQUESA), (-0.5, TURQUESA), (3.5, CINZA), (-3.5, CINZA)]:
    a1.axhline(v_, color=c_, ls="--", lw=1)
a1.fill_between(bt.index, -9, 9, where=bt["pos"] > 0, color=TURQUESA, alpha=0.15, label="comprado no spread")
a1.fill_between(bt.index, -9, 9, where=bt["pos"] < 0, color=VERMELHO, alpha=0.12, label="vendido no spread")
a1.set_ylim(bt["z"].min() - 0.5, bt["z"].max() + 0.5)
a1.set_ylabel("z-score")
a1.legend(fontsize=8, loc="upper left")
a1.set_title("VALE3 × BRAP4 fora da amostra", loc="left")
a2.plot(bt.index, bt["resultado"], color=VERMELHO if bt["resultado"].iloc[-1] < 0 else TURQUESA)
a2.axhline(0, color="black", lw=0.8)
a2.set_ylabel("resultado (%)")
fig.tight_layout()
print(f"resultado fora da amostra: {bt['resultado'].iloc[-1]:.1f}% | z máximo: {bt['z'].abs().max():.1f} em {bt['z'].abs().idxmax().date()}")
""")

md(r"""
Por que o spread "quebrou"? Com θ estimado abaixo de 1, uma alta **conjunta** grande das duas ações já muda o spread. Veja quanto cada uma subiu até o dia do z máximo:
""")

code(r"""
dz = bt["z"].abs().idxmax()
ini = bt.index[0]
for x in ["VALE3", "BRAP4"]:
    print(f"{x}: {100 * (precos.loc[dz, x] / precos.loc[ini, x] - 1):.0f}% de {ini.date()} a {dz.date()}")
""")

md(r"""
## 4. Varredura de pares

Testamos **todos** os pares, a 5%. Se nenhum fosse cointegrado de verdade, os valores-p seriam uniformes entre 0 e 1, e uns 5% cairiam abaixo de 0,05 só por acaso.
""")

code(r"""
cols = [c for c in precos.columns if c != "IBOV" and precos[c].loc[FORMACAO[0]:].notna().mean() > 0.95]
linhas = []
for a, b in itertools.combinations(cols, 2):
    f = lp.loc[FORMACAO[0]:FORMACAO[1], [a, b]].dropna()
    n = lp.loc[NEGOCIACAO[0]:NEGOCIACAO[1], [a, b]].dropna()
    linhas.append((a, b, coint(f[a], f[b])[1], coint(n[a], n[b])[1]))
varr = pd.DataFrame(linhas, columns=["a", "b", "p_formacao", "p_depois"])
sig = varr[varr.p_formacao < 0.05]
print(f"{len(varr)} pares | {len(sig)} 'cointegrados' na formação | esperado por acaso: {0.05 * len(varr):.0f} | "
      f"continuam depois: {(sig.p_depois < 0.05).sum()}")
sig.sort_values("p_formacao").head(8)
""")

code(r"""
fig, ax = plt.subplots(figsize=(8, 3))
ax.hist(varr["p_formacao"], bins=20, color=CINZA, edgecolor="white")
ax.axvline(0.05, color=VERMELHO, ls="--")
ax.set_xlabel("valor-p do teste de cointegração na formação")
ax.set_title("Distribuição dos valores-p de todos os pares", loc="left");
""")

md(r"""
Um detalhe que muda a conta: o teste de Engle-Granger **não é simétrico**. Regredir A em B e regredir B em A dão valores-p diferentes, então a varredura com os pares na ordem inversa acha outros "cointegrados". Mais um grau de liberdade para quem procura um resultado.
""")

code(r"""
for a, b in [("VALE3", "BRAP4"), ("BRAP4", "VALE3")]:
    f = lp.loc[FORMACAO[0]:FORMACAO[1], [a, b]].dropna()
    print(f"{a} em {b}: valor-p = {coint(f[a], f[b])[1]:.3f}")
""")

md(r"""
## 5. Overfitting de backtest

Cruzamento de médias móveis no Ibovespa: comprado quando a média curta está acima da longa. Escolhemos a melhor combinação entre 2019 e 2023 e olhamos o que ela fez depois.
""")

code(r"""
ib = precos["IBOV"].dropna()
r_ib = ib.pct_change().fillna(0)
DENTRO, FORA = ("2019-01-01", "2023-12-31"), ("2024-01-01", str(ib.index.max().date()))


def sharpe(r):
    return np.sqrt(252) * r.mean() / r.std() if r.std() > 0 else 0.0


grade = []
for curta in range(3, 61, 3):
    for longa in range(20, 241, 10):
        if longa <= 2 * curta:
            continue
        r = (ib.rolling(curta).mean() > ib.rolling(longa).mean()).astype(float).shift(1) * r_ib
        grade.append((curta, longa, sharpe(r.loc[DENTRO[0]:DENTRO[1]]), sharpe(r.loc[FORA[0]:FORA[1]])))
grade = pd.DataFrame(grade, columns=["curta", "longa", "sharpe_dentro", "sharpe_fora"])
melhor = grade.loc[grade.sharpe_dentro.idxmax()]
print(f"{len(grade)} estratégias. Campeã dentro da amostra: {melhor.curta:.0f} e {melhor.longa:.0f} dias, "
      f"Sharpe {melhor.sharpe_dentro:.2f} dentro e {melhor.sharpe_fora:.2f} fora.")
print(f"Comprar e segurar o Ibovespa fora da amostra: {sharpe(r_ib.loc[FORA[0]:FORA[1]]):.2f}")

fig, ax = plt.subplots(figsize=(6, 4.5))
ax.scatter(grade.sharpe_dentro, grade.sharpe_fora, s=10, color=CINZA, alpha=0.5)
ax.scatter([melhor.sharpe_dentro], [melhor.sharpe_fora], s=80, color=VERMELHO)
lim = [grade[["sharpe_dentro", "sharpe_fora"]].min().min(), grade[["sharpe_dentro", "sharpe_fora"]].max().max()]
ax.plot(lim, lim, ls=":", color="black")
ax.set_xlabel("Sharpe dentro da amostra")
ax.set_ylabel("Sharpe fora da amostra");
""")

md(r"""
## 6. Exercício: caça aos pares

1. Escolha um par com **motivo econômico**, antes de olhar os dados, e escreva o motivo em `MOTIVO`.
2. Rode as duas células abaixo: teste na formação e resultado fora da amostra.
3. Mude entrada, saída e stop **uma vez só**, e justifique.
4. Poste no chat: o par, o motivo, o ADF, o valor-p e o resultado fora da amostra, **e quantos pares você testou até chegar nele**.
""")

code(r"""
# Sua vez
A, B = "ITUB4", "ITSA4"
MOTIVO = "a Itaúsa é uma holding cujo principal ativo é a participação no Itaú"

meu = testar_par(A, B)
pd.Series(meu).drop(["const", "media", "dp"])
""")

code(r"""
# Sua vez: mude as regras uma vez só, e justifique
ENTRADA, SAIDA, STOP = 2.0, 0.5, 3.5

r = backtest(A, B, meu, entrada=ENTRADA, saida=SAIDA, stop=STOP)
ax = r["resultado"].plot(figsize=(8, 2.8), color=ROXO, title=f"{A} × {B}: resultado fora da amostra (%)")
ax.axhline(0, color="black", lw=0.8)
print(f"{A} × {B} | ADF {meu['adf']:.2f} | valor-p {meu['p_coint']:.3f} | fora da amostra {r['resultado'].iloc[-1]:.1f}% | motivo: {MOTIVO}")
""")

md(r"""
**Para discutir no final:** os pares da turma com motivo econômico se saíram melhor que os outros? E quantos pares, somando a turma toda, foram testados?
""")

nb = nbf.v4.new_notebook()
nb["cells"] = C
nb["metadata"] = {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                  "language_info": {"name": "python"}}
out = Path(__file__).resolve().parents[1] / "lab06-pares-var.ipynb"
nbf.write(nb, out)
print("ok", out, len(C), "células")
