"""Monta complementar/lab05-capitaliq-carteira.ipynb (sem executar)."""
from pathlib import Path

import nbformat as nbf

nb = nbf.v4.new_notebook()
C = []


def md(s):
    C.append(nbf.v4.new_markdown_cell(s.strip("\n")))


def code(s):
    C.append(nbf.v4.new_code_cell(s.strip("\n")))


md(r"""
# Lab 5: do Capital IQ Pro para a carteira

**Financial Analytics, PADS Insper.** Material de apoio às office hours do trabalho final. [![Abrir no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/padsInsper/202634-fa/blob/main/complementar/lab05-capitaliq-carteira.ipynb)

O enunciado do [trabalho final](https://padsinsper.github.io/202634-fa/trabalhos/final.html) pede três coisas que os preços sozinhos não entregam bem: uma **justificativa de negócios** para cada ativo, uma leitura do **beta** e uma **análise de risco** ligada a eventos reais. Este notebook mostra como o **S&P Capital IQ Pro** (licenciado pelo Insper) ajuda nessas três frentes, com uma carteira de exemplo.

Roteiro:

1. A carteira de exemplo: um ativo de cada setor do app *Monte sua Carteira*
2. O que baixamos do Capital IQ e como
3. Perfil fundamentalista
4. Conferência entre fontes
5. Beta: a nossa regressão contra o beta do Capital IQ
6. Fronteira eficiente e a carteira escolhida
7. Risco e eventos: um cenário de crise real
8. Volatilidade prevista com GARCH
9. Como levar isso para o trabalho final

> A carteira é arbitrária e tem fim didático. Nada aqui é recomendação de investimento.
""")

code(r"""
# No Colab o pacote arch não vem instalado
import importlib.util
if importlib.util.find_spec("arch") is None:
    %pip install -q arch
""")

code(r"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from arch import arch_model
from scipy.optimize import minimize

pd.set_option("display.float_format", lambda x: f"{x:,.2f}")
pd.set_option("display.max_columns", None)   # mostra todas as colunas das tabelas
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.3})
VERMELHO, CINZA, TURQUESA, ROXO = "#E50505", "#5B5B5B", "#3ACC9F", "#730D9F"

# Os dados ficam em complementar/lab05/ no repositório e também no site da disciplina.
# Rodando de dentro de complementar/, lê a cópia local; em qualquer outro lugar (Colab), baixa do site.
SITE = "https://padsinsper.github.io/202634-fa/complementar/lab05/"


def ler(nome, **kw):
    local = Path("lab05") / nome
    return pd.read_csv(local if local.exists() else SITE + nome, **kw)
""")

md(r"""
## 1. A carteira de exemplo

Pegamos **um representante de cada setor** do app [Monte sua Carteira](https://padsinsper.github.io/202634-fa/labs/app-carteira.html). A escolha é arbitrária: a ideia é ter ativos com histórias bem diferentes, para que o Capital IQ tenha o que contar.

| Setor no app | Ativo | Por que é interessante para o exemplo |
|---|---|---|
| Fundos imobiliários | HGLG11 (CSHG Logística) | Renda de aluguel, pouca correlação com a bolsa |
| Bancos e financeiro | ITUB4 (Itaú) | Maior banco privado do país; métricas de banco são outras |
| Commodities e materiais | VALE3 (Vale) | Exposta a minério, China e dólar |
| Consumo e varejo | ABEV3 (Ambev) | Defensiva, caixa líquido |
| Indústria e serviços | WEGE3 (WEG) | Crescimento e múltiplos altos |
| Energia e utilities | EGIE3 (Engie Brasil) | Receita regulada, dividendos, dívida alta |
| Saúde | RDOR3 (Rede D'Or) | Hospitais e seguros, setor doméstico |
| Exterior | AAPL (Apple) | Diversificação internacional e cambial |
""")

md(r"""
## 2. O que baixamos do Capital IQ e como

O acesso ao Capital IQ Pro é pelo OpenAthens, com o login do Insper; quem ainda não tem acesso solicita à Biblioteca Telles (biblioteca@insper.edu.br). Para cada empresa usamos duas telas, a **Corporate Profile** e a ***Key Developments***. O passo a passo, com a WEG como exemplo (os números em vermelho indicam onde clicar ou o que ler):

**Passo 1. Buscar a empresa.** Clique na caixa *Search*, no alto à esquerda, e digite o ticker (1). Escolha o resultado marcado como **Corporate Profile** (2). Cuidado para não abrir o *Security Detail*, que é a página do papel, e não da empresa.

![](https://padsinsper.github.io/202634-fa/complementar/lab05/img/ciq_1_busca.jpg)

**Passo 2. Conferir a moeda e exportar.** No alto da página, o seletor *Currency* (1) define a moeda de todos os números; na nossa conta estava em dólar. O botão **Export** (2) gera o arquivo da página: *Page Export* traz as tabelas que aparecem na tela.

![](https://padsinsper.github.io/202634-fa/complementar/lab05/img/ciq_2_perfil_export.jpg)

**Passo 3. Ler os dados.** Rolando a página:

1. ***Market Data***: *Beta 2Y*, *Dividend Yield*, valor de mercado (*Market Cap.*) e *Total Enterprise Value*;
2. ***Financial Highlights***: receita, EBITDA, lucro, dívida líquida e ROE dos últimos 12 meses (LTM, *last twelve months*), comparados com os 12 meses anteriores;
3. ***Multiples***: P/L (*Price/Earnings*), EV/EBITDA, P/VP, tanto LTM quanto projetados para os próximos 12 meses (NTM, *next twelve months*, pelo consenso de analistas).

![](https://padsinsper.github.io/202634-fa/complementar/lab05/img/ciq_3_dados.jpg)

**Passo 4. Abrir os eventos da empresa.** No menu lateral, expanda *News, Events and Filings* (1) e clique em ***Key Developments*** (2).

![](https://padsinsper.github.io/202634-fa/complementar/lab05/img/ciq_4_menu_keydev.jpg){width=60%}

**Passo 5. Ampliar o período.** O padrão mostra só 6 meses. Abra *FILTERS* (1) e escolha *3 years* em *Date Range* (2). Em *Key Developments* dá para filtrar por tipo de evento (por exemplo, só *Announcement of Earnings*, a divulgação de resultados).

![](https://padsinsper.github.io/202634-fa/complementar/lab05/img/ciq_5_keydev_filtro.jpg)

Como eram poucos campos de 8 ativos, copiamos à mão os que interessavam para dois CSVs pequenos, com a data da extração (**02/12/2026**). Com mais ativos, o caminho é o **Export** (ou o *Screener*, que monta uma tabela de várias empresas de uma vez):

- `capitaliq_perfil.csv`: uma linha por ativo, com os campos do *Corporate Profile*;
- `capitaliq_eventos.csv`: eventos selecionados dos *Key Developments* e das notícias.

Três cuidados que apareceram logo de cara, e que valem para qualquer base profissional:

- **Moeda**: o Capital IQ mostrou tudo em **dólar** (na configuração da nossa conta). Para empresas brasileiras, ou troque o *Currency* para BRL na tela, ou trabalhe com razões (margens, múltiplos, ROE), que dependem bem menos da moeda.
- **Cobertura desigual**: para o FII há preço e beta, mas não há demonstrações padronizadas; o número de cotas mostrado era de 2024.
- **Bancos são diferentes**: para o Itaú o Capital IQ não mostra receita nem dívida líquida, e sim ROAE, índice de Basileia, margem financeira. Comparar EV/EBITDA de banco com o de indústria não faz sentido.

Os preços diários vêm do `yfinance`, e o CDI e a PTAX, do Banco Central (script `baixar_precos.py`, salvo em `precos.csv` para o resultado não mudar a cada execução). O Capital IQ também exporta séries de preço, e usamos os preços dele para conferir os do Yahoo na seção 4.
""")

code(r"""
perfil = ler("capitaliq_perfil.csv").set_index("ticker")
eventos = ler("capitaliq_eventos.csv", parse_dates=["data"])
precos = ler("precos.csv", index_col=0, parse_dates=True)

perfil
""")

md(r"""
O que é cada coluna, em linguagem simples. Valores em dinheiro estão em **milhões de dólares** (US\$ mi); células vazias são campos que o Capital IQ não tem para aquele ativo (o FII quase não tem dados de balanço, e para bancos receita, EBITDA e dívida líquida não se aplicam do mesmo jeito).

| Coluna | O que é |
|---|---|
| `ticker` | Código da ação na bolsa (B3 ou Nasdaq) |
| `yf_ticker` | O mesmo código no Yahoo Finance (o `.SA` indica a B3) |
| `empresa` | Nome da empresa ou do fundo |
| `setor_app` | Setor no app *Monte sua Carteira*, usado para escolher um ativo de cada |
| `industria_ciq` | Atividade principal da empresa na classificação do Capital IQ |
| `mi_key` | Código interno da empresa no Capital IQ (aparece no endereço da página) |
| `preco_usd` | Preço de uma ação em 02/12/2026, em dólar |
| `beta` | Quanto a ação costuma oscilar quando o mercado oscila. Beta 1: acompanha o mercado; 0,5: oscila metade; negativo: tende a ir na direção contrária |
| `beta_janela` | Quantos anos de histórico foram usados para calcular o beta |
| `dividend_yield_pct` | Dividendos pagos nos últimos 12 meses, em % do preço da ação. É como o "aluguel" que a ação paga ao dono |
| `market_cap_usd_mi` | Valor de mercado: preço da ação vezes o número de ações. Quanto a bolsa diz que a empresa vale |
| `tev_usd_mi` | Valor da firma (*enterprise value*): valor de mercado mais as dívidas, menos o caixa. Quanto custaria comprar a empresa inteira, assumindo as dívidas dela |
| `receita_ltm_usd_mi` | Receita: tudo o que a empresa vendeu nos últimos 12 meses (LTM) |
| `receita_ltm_ant_usd_mi` | A mesma receita, nos 12 meses anteriores (para medir o crescimento) |
| `ebitda_ltm_usd_mi` | EBITDA: o lucro da operação antes de juros, impostos e da depreciação de máquinas e prédios. Uma aproximação do caixa que o negócio gera |
| `lucro_liq_ltm_usd_mi` | Lucro líquido: o que sobra depois de todos os custos, juros e impostos, nos últimos 12 meses |
| `lucro_liq_ltm_ant_usd_mi` | O mesmo lucro, nos 12 meses anteriores |
| `divida_liquida_usd_mi` | Dívida líquida: dívidas menos o dinheiro em caixa. Negativa quando a empresa tem mais caixa do que dívida |
| `roe_pct` | Retorno sobre o patrimônio (ROE): lucro dividido pelo dinheiro que os sócios têm na empresa. Quanto a empresa rende para os donos, em % ao ano |
| `pl_ltm` | Preço sobre lucro (P/L): quantos anos do lucro atual seriam necessários para "pagar" o preço da ação. Alto: o mercado espera crescimento (ou o lucro caiu) |
| `pl_ntm` | O mesmo P/L, mas com o lucro que os analistas projetam para os próximos 12 meses (NTM) |
| `ev_ebitda_ltm` | Valor da firma sobre EBITDA: parecido com o P/L, mas leva a dívida em conta. Útil para comparar empresas com níveis de dívida diferentes |
| `p_vp` | Preço sobre valor patrimonial (P/VP): quanto o mercado paga por cada real de patrimônio que aparece no balanço |
| `free_float_pct` | Parcela das ações que circula livremente na bolsa, fora das mãos do controlador. Quanto menor, menos ações disponíveis para negociar |
""")

md(r"""
## 3. Perfil fundamentalista

Com os *Financial Highlights* calculamos quatro indicadores que costumam entrar na justificativa de negócios:

- **margem EBITDA** (EBITDA / receita): quanto da receita vira geração de caixa operacional;
- **crescimento da receita** nos últimos 12 meses;
- **dívida líquida / EBITDA**: quantos anos de geração de caixa pagariam a dívida (negativo significa caixa líquido);
- **P/L** (preço / lucro) e **EV/EBITDA**: quanto o mercado paga pela empresa.
""")

code(r"""
f = perfil.copy()
f["margem_ebitda_pct"] = 100 * f["ebitda_ltm_usd_mi"] / f["receita_ltm_usd_mi"]
f["cresc_receita_pct"] = 100 * (f["receita_ltm_usd_mi"] / f["receita_ltm_ant_usd_mi"] - 1)
f["div_liq_ebitda"] = f["divida_liquida_usd_mi"] / f["ebitda_ltm_usd_mi"]
f["valor_mercado_usd_bi"] = f["market_cap_usd_mi"] / 1000

colunas = ["valor_mercado_usd_bi", "margem_ebitda_pct", "cresc_receita_pct", "div_liq_ebitda",
           "roe_pct", "pl_ltm", "pl_ntm", "ev_ebitda_ltm", "dividend_yield_pct"]
f[colunas]
""")

code(r"""
fig, axes = plt.subplots(2, 2, figsize=(11, 6.5))
paineis = [("margem_ebitda_pct", "Margem EBITDA (%)"), ("div_liq_ebitda", "Dívida líquida / EBITDA (x)"),
           ("pl_ntm", "P/L projetado, próximos 12 meses (x)"), ("dividend_yield_pct", "Dividend yield (%)")]
for ax, (col, titulo) in zip(axes.flat, paineis):
    s = f[col].dropna().sort_values()
    cores = [VERMELHO if v == s.max() else CINZA for v in s]
    ax.barh(s.index, s.values, color=cores)
    ax.axvline(0, color="black", lw=0.8)
    ax.set_title(titulo, fontsize=10, loc="left")
fig.suptitle("Perfil fundamentalista da carteira (Capital IQ Pro: dados LTM até set/2026; P/L projetado NTM)",
             x=0.01, ha="left")
fig.tight_layout()
""")

md(r"""
O que já dá para contar sobre cada ativo, só com essa tabela:

- **Ambev e WEG têm caixa líquido** (dívida líquida negativa); **Engie** é a mais alavancada (cerca de 3,5 vezes o EBITDA), típico de geradora de energia com receita contratada de longo prazo.
- **WEG** é negociada a múltiplos de empresa de crescimento (P/L acima de 25), enquanto **Vale** e **Engie** estão em múltiplos baixos pelo P/L projetado.
- O **P/L dos últimos 12 meses da Vale (114x)** não quer dizer que ela esteja cara: o lucro dos últimos 12 meses caiu muito (US\$ 420 milhões contra US\$ 5,3 bilhões nos 12 meses anteriores, colunas `lucro_liq_ltm_usd_mi` e `lucro_liq_ltm_ant_usd_mi`), e o P/L projetado volta para 7,8x. Por isso o gráfico usa o P/L projetado. Um múltiplo isolado engana; olhe sempre o numerador e o denominador.
- O **dividend yield** do Itaú (0,78%) parece baixo para o histórico do banco, e o da Rede D'Or (8,3%) parece alto para uma empresa de saúde em crescimento (pode ser um dividendo extraordinário). Antes de usar números desses na apresentação, confira em outra fonte (a página de RI da empresa, por exemplo). Dado de base profissional também tem problema.
- Cuidado com a moeda também nas razões: o **crescimento da receita** foi calculado em dólar, então inclui a variação do câmbio. O crescimento de 20% da Engie em dólar não é o crescimento em reais. Margens e múltiplos são menos afetados, porque numerador e denominador estão na mesma moeda.
""")

md(r"""
## 4. Conferência entre fontes

A regra é sempre a mesma: **documente a fonte e a data, e confira algumas observações contra uma segunda fonte**. O Capital IQ mostrou o último preço em dólar; convertendo pelo câmbio do dia, deve bater com o fechamento do `yfinance` em reais.
""")

code(r"""
dia = pd.Timestamp("2026-12-02")
cambio = precos.loc[dia, "BRL=X"]
conf = pd.DataFrame({"capitaliq_usd": perfil["preco_usd"]})
conf["capitaliq_convertido"] = np.where(conf.index == "AAPL", conf["capitaliq_usd"], conf["capitaliq_usd"] * cambio)
conf["yfinance"] = [precos.loc[dia, perfil.loc[t, "yf_ticker"]] for t in conf.index]
conf["diferenca_pct"] = 100 * (conf["capitaliq_convertido"] / conf["yfinance"] - 1)
print(f"Câmbio usado (BRL=X no Yahoo em {dia:%d/%m/%Y}): {cambio:.4f}")
conf
""")

md(r"""
As diferenças ficam em torno de 0,2%, praticamente iguais para todos os ativos brasileiros, o que indica que a diferença vem do câmbio. O Capital IQ converte por uma taxa e o Yahoo publica a sua em outro horário. A Apple, que não passa por conversão, bate exatamente. É o tipo de conferência que vale um slide de apêndice: mostra ao comitê que os números foram checados.
""")

md(r"""
## 5. Beta: a nossa regressão contra o beta do Capital IQ

Preparamos os retornos diários no calendário da B3. A Apple negocia em Nova York, então:

- nos dias com pregão na B3 e sem pregão em Nova York, repetimos o último preço da Apple; nos feriados da B3, o retorno da Apple se acumula no pregão seguinte;
- convertemos a Apple para **reais**, porque é o retorno que um investidor brasileiro tem: preço em dólar vezes o câmbio.

Qual câmbio? O `BRL=X` do Yahoo parece natural, mas a cotação dele chega com **um dia de defasagem** em relação ao fechamento da B3. O retorno do dólar no Yahoo quase não se correlaciona com o do Ibovespa no mesmo dia, e se correlaciona fortemente com o do dia anterior (veja abaixo). Usamos a **PTAX** do Banco Central, fixada à tarde do próprio dia. Detalhes assim mudam betas e retornos diários; vale sempre fazer esse teste quando se misturam mercados.
""")

code(r"""
r_fx = precos[["BRL=X", "PTAX", "^BVSP"]].dropna().pct_change().dropna()
pd.DataFrame({
    "mesmo dia": [r_fx[c].corr(r_fx["^BVSP"]) for c in ["BRL=X", "PTAX"]],
    "câmbio do dia seguinte": [r_fx[c].shift(-1).corr(r_fx["^BVSP"]) for c in ["BRL=X", "PTAX"]],
}, index=["BRL=X (Yahoo)", "PTAX (Banco Central)"]).rename_axis("correlação com o Ibovespa")
""")

code(r"""
br = ["HGLG11.SA", "ITUB4.SA", "VALE3.SA", "ABEV3.SA", "WEGE3.SA", "EGIE3.SA", "RDOR3.SA"]
px = precos.ffill(limit=3)[precos["^BVSP"].notna()].copy()
px["AAPL_BRL"] = px["AAPL"] * px["PTAX"]

ativos = br + ["AAPL_BRL"]
nomes = dict(zip(ativos, [t.replace(".SA", "") for t in br] + ["AAPL (R$)"]))
ret = px[ativos + ["^BVSP"]].pct_change().dropna()
cdi_dia = (px["CDI"] / 100).reindex(ret.index).ffill()
print(ret.index.min().date(), "a", ret.index.max().date(), "|", len(ret), "pregões")
""")

md(r"""
O Capital IQ informa um *Beta 2Y*, ou seja, calculado com dois anos de dados. Estimamos o beta pela regressão $r_{i,t} = \alpha + \beta\, r_{m,t} + \varepsilon_t$ nos mesmos dois anos, com retornos **diários** e **semanais**, contra o Ibovespa. Para a Apple, calculamos também em dólar contra o S&P 500, que é a referência natural para uma ação americana.
""")

code(r"""
def beta(y, x):
    return np.polyfit(x, y, 1)[0]

ini = ret.index.max() - pd.DateOffset(years=2)
r2 = ret.loc[ini:]
sem = px[ativos + ["^BVSP"]].loc[ini:].resample("W-FRI").last().pct_change().dropna()

tab = pd.DataFrame({
    "beta_diario_ibov": [beta(r2[a], r2["^BVSP"]) for a in ativos],
    "beta_semanal_ibov": [beta(sem[a], sem["^BVSP"]) for a in ativos],
    "beta_capitaliq": perfil["beta"].values,
    "janela_capitaliq": perfil["beta_janela"].values,
}, index=[nomes[a] for a in ativos])

us = precos[["AAPL", "^GSPC"]].dropna().loc[ini:].pct_change().dropna()
print(f"Apple em dólar contra o S&P 500 (diário, 2 anos): beta = {beta(us['AAPL'], us['^GSPC']):.2f}")
tab
""")

md(r"""
Como ler a tabela:

- Para **Vale, WEG e o FII** a nossa regressão fica perto do número do Capital IQ. Para **Itaú, Rede D'Or, Engie e Ambev**, a regressão contra o Ibovespa dá betas de duas a quase quatro vezes maiores. (Repare também que o beta do FII no Capital IQ é de 3 anos, e não de 2.) A diferença vem de **escolhas de método**: frequência dos retornos, janela, índice de referência, moeda. (Não é o *beta ajustado de Blume*, que alguns provedores usam: ele puxa o beta na direção de 1, o que deixaria os números do Capital IQ mais altos, e não mais baixos.) A definição exata do campo aparece passando o mouse sobre *Beta 2Y* no Capital IQ. **Um beta sem a definição não é comparável com outro beta.**
- Até entre as nossas duas regressões o beta muda: o da WEG cai de 0,42 (diário) para 0,23 (semanal).
- **Rede D'Or e Itaú** têm os maiores betas contra o Ibovespa: são empresas domésticas, e o Itaú é uma fatia grande do próprio índice.
- O **FII** tem beta baixo, e a **Apple em reais** tem beta ligeiramente **negativo** contra o Ibovespa: quando a bolsa brasileira cai, o real costuma se desvalorizar, e a Apple convertida compensa a queda. Contra o S&P 500, em dólar, o beta da Apple volta para perto de 1, que é a ordem de grandeza que o Capital IQ mostra.
- Para o trabalho: **diga qual índice, qual frequência e qual janela** você usou, e, se quiser, compare com o beta do Capital IQ explicando a diferença.
""")

md(r"""
## 6. Fronteira eficiente e a carteira escolhida

Estimamos a carteira com os dados **de dez/2023 até 30/09/2026**, antes da eleição. Assim a seção 7 testa a carteira num choque que ela não "viu" (fora da amostra). Os betas da seção 5 usaram os dois últimos anos, para comparar com o *Beta 2Y*. No trabalho, deixem a janela explícita em cada análise.

Usamos o retorno médio diário (média aritmética) e a covariância, anualizados, e o CDI composto do período como taxa livre de risco. Restrições: sem venda a descoberto e no máximo 25% por ativo, para evitar soluções concentradas demais.
""")

code(r"""
FIM_ESTIMACAO = "2026-09-30"
est = ret.loc[:FIM_ESTIMACAO, ativos]
mu = est.mean() * 252
cov = est.cov() * 252
cdi_est = cdi_dia.loc[:FIM_ESTIMACAO]
rf = (1 + cdi_est).prod() ** (252 / len(cdi_est)) - 1
n, LIM = len(ativos), 0.25
lim = [(0, LIM)] * n
soma1 = {"type": "eq", "fun": lambda w: w.sum() - 1}

def vol(w):
    return np.sqrt(w @ cov.values @ w)

def otimiza(obj, extra=()):
    return minimize(obj, np.full(n, 1 / n), bounds=lim, constraints=[soma1, *extra]).x

w_min = otimiza(vol)
w_sharpe = otimiza(lambda w: -(w @ mu.values - rf) / vol(w))
w_igual = np.full(n, 1 / n)

# retorno máximo possível com o limite de 25%: os quatro maiores retornos com peso cheio
ret_max = otimiza(lambda w: -(w @ mu.values)) @ mu.values
alvos = np.linspace(w_min @ mu.values, ret_max * 0.999, 25)
fronteira = [vol(otimiza(vol, [{"type": "eq", "fun": lambda w, a=a: w @ mu.values - a}])) for a in alvos]

carteiras = pd.DataFrame({"Pesos iguais": w_igual, "Mínima variância": w_min, "Máximo Sharpe": w_sharpe},
                         index=[nomes[a] for a in ativos])
resumo = pd.DataFrame({c: {"retorno_aa": w @ mu.values, "vol_aa": vol(w), "sharpe": (w @ mu.values - rf) / vol(w)}
                       for c, w in zip(carteiras.columns, carteiras.T.values)})
print(f"CDI do período de estimação (taxa livre de risco): {rf:.1%} ao ano")
display((100 * carteiras).round(1))
resumo
""")

code(r"""
fig, ax = plt.subplots(figsize=(8, 5))
ax.plot(np.array(fronteira) * 100, alvos * 100, color=CINZA, lw=2, label="Fronteira (máx. 25% por ativo)")
ax.scatter(np.sqrt(np.diag(cov)) * 100, mu * 100, color=CINZA, s=25)
for a in ativos:
    ax.annotate(nomes[a], (np.sqrt(cov.loc[a, a]) * 100, mu[a] * 100), fontsize=8,
                xytext=(4, 2), textcoords="offset points")
for (nome, w), cor in zip(carteiras.items(), [ROXO, TURQUESA, VERMELHO]):
    ax.scatter(vol(w.values) * 100, w.values @ mu.values * 100, s=90, color=cor, label=nome, zorder=3)
ax.axhline(rf * 100, color="black", lw=0.8, ls=":")
ax.text(ax.get_xlim()[1], rf * 100, " CDI", va="center", fontsize=8)
ax.set_xlabel("Volatilidade anual (%)")
ax.set_ylabel("Retorno médio anual (%)")
ax.set_title("Fronteira eficiente estimada de dez/2023 a set/2026", loc="left")
ax.legend(fontsize=8, loc="upper left");
""")

md(r"""
Repare no que a otimização fez com a carteira "um de cada setor":

- o **máximo Sharpe** colocou o limite de 25% em quatro ativos (Itaú, WEG, Rede D'Or e Apple) e zerou os outros quatro. Os setores sumiram: o otimizador escolhe os vencedores do passado;
- a **mínima variância** diversifica mais, mas rendeu pouco acima do CDI no período, e por isso tem Sharpe perto de zero.

Aqui o Capital IQ volta a ajudar: a otimização usa só o **passado**, e o perfil fundamentalista ajuda a julgar se aquele passado é uma boa referência. Uma ação que subiu muito por expansão de múltiplo (P/L alto) não vai necessariamente repetir o retorno; uma empresa muito alavancada sofre mais se os juros subirem. **A fronteira diz o que aconteceu; a justificativa de negócios diz por que você acredita que a carteira faz sentido daqui para a frente.**

Para o resto do notebook seguimos com a carteira de **máximo Sharpe**, só para ilustrar. No trabalho, a escolha do ponto da fronteira precisa de justificativa (perfil de risco, propósito da carteira). As características dela, ponderadas pelos pesos:
""")

code(r"""
w = pd.Series(w_sharpe, index=ativos)
r_cart = ret[ativos] @ w      # rebalanceamento diário: simplificação comum em aula
pond = pd.Series({
    "beta da regressão (diário, Ibovespa)": beta(r_cart.loc[ini:], r2["^BVSP"]),
    "beta ponderado do Capital IQ": (w.values * perfil["beta"].values).sum(),
    "dividend yield ponderado (%)": np.nansum(w.values * perfil["dividend_yield_pct"].values),
    "peso no exterior (%)": 100 * w["AAPL_BRL"],
})
pond.round(2)
""")

md(r"""
O beta de uma carteira é a média ponderada dos betas dos ativos. Pela nossa regressão ele fica abaixo de 1 (a Apple em reais e a WEG puxam para baixo); pelo Capital IQ, ainda menor. De novo: os dois números medem coisas um pouco diferentes, e o que importa é dizer qual deles você usa. A seção seguinte mostra se essa proteção funcionou quando precisou.
""")

md(r"""
## 7. Risco e eventos: um cenário de crise real

O enunciado pede para relacionar o risco com eventos e perguntar como a carteira se comportaria numa crise. Em vez de inventar um cenário, dá para olhar uma crise que aconteceu no período. Um jeito prático de achá-la:

1. calcular a volatilidade móvel e os maiores movimentos da carteira e dos ativos;
2. procurar nos **Key Developments** e nas notícias do Capital IQ o que aconteceu naqueles dias.
""")

code(r"""
grandes = pd.concat({nomes[a]: ret[a] for a in ativos} | {"Carteira": r_cart, "Ibovespa": ret["^BVSP"]}, axis=1)
longo = grandes.stack().rename_axis(["data", "ativo"]).rename("retorno_pct") * 100
maiores = longo.loc[longo.abs().sort_values(ascending=False).index[:12]].reset_index()
maiores
""")

md(r"""
Metade da lista cai em 05/10/2026 e 26/10/2026, os primeiros pregões depois do primeiro e do segundo turno da eleição presidencial. No Capital IQ, a Rede D'Or e o Itaú **não têm nenhum evento próprio** nessas datas, e a manchete nas notícias é de queda da bolsa e do real após o resultado. Isso indica **risco sistêmico**, e não notícia das empresas.

Outros dias da lista têm explicação nos Key Developments da própria empresa: a Ambev subiu 15% em 05/05/2026, dia do resultado do 1º trimestre, e a WEG subiu 10% em 22/07/2026, dia do resultado do 2º trimestre. Isso é **risco específico**. (A alta de quase 18% da Apple em reais em 09/04/2025, e a queda de 10,6% em 03/04/2025, vêm do mercado americano: a queda veio com o anúncio de tarifas comerciais pelos EUA, e a alta no dia em que parte delas foi suspensa. É risco de mercado, mas de outro mercado.)

Esse contraste é exatamente o que o CAPM separa: o beta mede a exposição ao primeiro tipo de risco, e o segundo diminui com a diversificação (diminui, mas não some: a seguir, uma notícia da WEG mexe na carteira inteira).
""")

code(r"""
eventos
""")

code(r"""
acum = pd.DataFrame({"Carteira (máximo Sharpe)": (1 + r_cart).cumprod(),
                     "Ibovespa": (1 + ret["^BVSP"]).cumprod()})
vol21 = r_cart.rolling(21).std() * np.sqrt(252) * 100

fig, (a1, a2) = plt.subplots(2, 1, figsize=(11, 7), sharex=True, gridspec_kw={"height_ratios": [3, 2]})
a1.plot(acum.index, acum.iloc[:, 0], color=VERMELHO, label=acum.columns[0])
a1.plot(acum.index, acum.iloc[:, 1], color=CINZA, label=acum.columns[1])
a1.set_ylabel("R$ 1 investido em dez/2023")
a1.legend(fontsize=8, loc="upper left")
a2.plot(vol21.index, vol21, color=ROXO)
a2.set_ylabel("Vol. móvel 21 dias (% a.a.)")
for _, e in eventos.iterrows():
    cor = VERMELHO if e["ativo"] == "Mercado" else TURQUESA
    for ax in (a1, a2):
        ax.axvline(e["data"], color=cor, lw=0.8, ls="--", alpha=0.7)
a2.text(pd.Timestamp("2026-10-26"), a2.get_ylim()[1] * 0.92, "2º turno ", ha="right", fontsize=8, color=VERMELHO)
a2.text(pd.Timestamp("2026-07-22"), a2.get_ylim()[1] * 0.92, "WEG 2T26 ", ha="right", fontsize=8, color=TURQUESA)
a1.set_title("Carteira contra o Ibovespa, com eventos do Capital IQ (vermelho: mercado; turquesa: empresa)",
             loc="left", fontsize=10)
fig.tight_layout()
""")

md(r"""
Quanto cada ativo contribuiu na semana da eleição. A contribuição é o peso vezes o retorno do ativo entre os fechamentos de 23/10 e de 30/10/2026; a soma é o retorno de quem montou a carteira em 23/10 e não mexeu nela durante a semana.
""")

code(r"""
janela = ret.loc["2026-10-26":"2026-10-30", ativos]
contrib = (w * ((1 + janela).prod() - 1) * 100)[w > 0.005].rename(index=nomes).sort_values()
fig, ax = plt.subplots(figsize=(8, 3.8))
ax.barh(contrib.index, contrib.values, color=[VERMELHO if v < 0 else TURQUESA for v in contrib])
ax.axvline(0, color="black", lw=0.8)
ax.set_xlabel("Contribuição para o retorno da carteira (pontos percentuais)")
ax.set_title(f"Semana do 2º turno: carteira {contrib.sum():.1f}% contra Ibovespa "
             f"{100 * ((1 + ret.loc['2026-10-26':'2026-10-30', '^BVSP']).prod() - 1):.1f}%", loc="left", fontsize=10);
""")

md(r"""
Na semana, a carteira caiu cerca de 7%, menos da metade do Ibovespa (18%). Dois ativos explicam a diferença, e cada um por um motivo:

- a **Apple em reais** subiu cerca de 7% porque a PTAX passou de R\$ 5,04 para R\$ 5,42. O câmbio, que na tabela de betas parecia um detalhe técnico, virou **proteção** no pior momento.
- a **WEG** subiu 13% na semana da eleição. Os *Key Developments* ajudam a ler esse movimento, mas não o explicam sozinhos: a ação tinha **caído** depois do resultado do 3º trimestre (de R\$ 48,79 em 20/10 para R\$ 42,73 em 23/10), e na semana da eleição veio o anúncio de uma aquisição nos EUA (26/10). Parte da alta pode ser essa notícia, parte pode ser só a recuperação da queda anterior. Ao ligar evento e preço, vale olhar alguns dias antes e depois.

Rede D'Or e Itaú foram os que mais caíram, coerente com os betas mais altos. E a proteção do dólar tem lado: ela funciona num choque **brasileiro**, mas não num choque americano (em 03/04/2025, com o anúncio das tarifas nos EUA, a Apple em reais caiu 10,6%).

Como a carteira foi estimada só com dados até setembro, esse é um teste **fora da amostra**, mas de um único evento. Para a apresentação, isso vira uma frase de comitê: *"no choque eleitoral de outubro a carteira caiu 7%, contra 18% do Ibovespa: um quarto dela está em dólar, e a WEG subiu na mesma semana"*.
""")

md(r"""
## 8. Volatilidade prevista com GARCH

Para fechar o ciclo do enunciado: um GARCH(1,1) com resíduos $t$ de Student nos retornos da carteira, com a previsão um passo à frente.
""")

code(r"""
y = 100 * np.log1p(r_cart)
res = arch_model(y, mean="Constant", vol="GARCH", p=1, q=1, dist="t").fit(disp="off")
print(res.params.round(3))
print(f"Persistência (alpha + beta): {res.params['alpha[1]'] + res.params['beta[1]']:.3f}")
prev = np.sqrt(res.forecast(horizon=1).variance.iloc[-1, 0])
print(f"\nVolatilidade prevista para o próximo pregão: {prev:.2f}% ao dia ({prev * np.sqrt(252):.1f}% ao ano)")
print(f"Volatilidade média do período: {y.std():.2f}% ao dia ({y.std() * np.sqrt(252):.1f}% ao ano)")
""")

code(r"""
fig, ax = plt.subplots(figsize=(11, 3.8))
cv = res.conditional_volatility * np.sqrt(252)
ax.plot(cv.index, cv, color=ROXO, lw=1)
ax.axhline(y.std() * np.sqrt(252), color=CINZA, ls=":", lw=1, label="média do período")
for _, e in eventos[eventos["ativo"] == "Mercado"].iterrows():
    ax.axvline(e["data"], color=VERMELHO, lw=0.8, ls="--")
ax.set_ylabel("% ao ano")
ax.set_title("Volatilidade condicional da carteira (GARCH(1,1), t de Student)", loc="left", fontsize=10)
ax.legend(fontsize=8);
""")

md(r"""
A volatilidade condicional salta no choque eleitoral e decai devagar, porque a persistência estimada ($\alpha + \beta \approx 0{,}98$) é alta. A previsão um passo à frente (cerca de 21% ao ano) ainda está acima da média do período (cerca de 17%): a volatilidade estimada ainda não voltou à média. Isso também entra na conversa com o comitê: **o risco de hoje não é o risco médio dos últimos três anos.**

> **No trabalho** o enunciado pede mais do que isto: um modelo **por ativo**, comparando variantes (GARCH, GJR-GARCH, EGARCH) e distribuições (normal, $t$, assimétrica) por AIC/BIC, com a previsão um passo à frente de cada ativo e depois a da carteira otimizada. Aqui ajustamos só a carteira, para ligar a volatilidade aos eventos.
""")

md(r"""
## 9. Como levar isso para o trabalho final

| Parte do enunciado | O que o Capital IQ acrescenta | Onde fica no Capital IQ |
|---|---|---|
| 1. Seleção de Ativos | Descrição do negócio, indústria, tamanho, margens, alavancagem, múltiplos (seção 3) | *Corporate Profile*, *Financial Highlights*, *Multiples* |
| 2. Modelagem de Volatilidade | Eventos que explicam picos de volatilidade: resultados, paradas, M&A (seções 7 e 8) | *Key Developments* (filtre 3 anos), *News* |
| 3. CAPM e Otimização de Portfólio | Beta de referência para comparar com o seu, com a definição do campo (seções 5 e 6) | *Market Data*, campo *Beta 2Y* |
| 4. Análise de risco | Cenário de crise real, alavancagem e dividendos (risco de juros), exposição a câmbio (seção 7) | *Key Developments*, *News*; não explorados aqui: *Agency Ratings* (ratings de crédito) |
| 5. Apresentação e Conclusão | Frases do *earnings call* e números do consenso para dar contexto | Não explorados aqui: *Transcripts*, *Estimates* |

Checklist antes de usar um número do Capital IQ na apresentação:

- [ ] Anotei a **data da extração** e a **moeda**?
- [ ] O indicador faz sentido para o **tipo de empresa** (banco, FII, indústria)?
- [ ] Conferi pelo menos um número contra **outra fonte**?
- [ ] Sei a **definição** do campo (janela, frequência, índice, LTM ou projetado)?

Para levar desta sessão:

1. **O Capital IQ dá a história; os preços dão os números.** Os dois juntos fazem a justificativa de negócios.
2. **Todo beta e todo múltiplo precisam de definição, data e moeda.**
3. **Ligue cada pico de risco a um evento**, e diga se ele foi sistêmico ou específico.

> **Sobre os dados**: os números do Capital IQ deste notebook foram copiados manualmente da plataforma em 02/12/2026, para uso acadêmico na disciplina. O uso do Capital IQ segue os termos de licença do Insper; ao usar no trabalho, cite a fonte (*S&P Capital IQ Pro, acesso via Biblioteca Telles, data*).
""")

nb["cells"] = C
nb["metadata"] = {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                  "language_info": {"name": "python"}}
out = Path("complementar/lab05-capitaliq-carteira.ipynb")
nbf.write(nb, out)
print("ok", out, len(C), "células")
