"""Gera os dados do Lab 6 (tópicos avançados): CSVs para o notebook e a página
interativa, e o bloco de dados dos slides.

Rode da raiz do repositório:

    python complementar/lab06/gerar_dados.py            # usa os CSVs já baixados
    python complementar/lab06/gerar_dados.py --baixar   # baixa de novo (yfinance e Banco Central)

Saídas:
    complementar/lab06/precos_b3.csv   preços ajustados diários de 30 ações da B3 e do Ibovespa
    complementar/lab06/macro.csv       câmbio (R$/US$, média mensal) e IPCA (% ao mês)
    slides/lab06/recursos/dados_lab06.js
"""
import itertools
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.api import VAR
from statsmodels.tsa.stattools import adfuller, coint

warnings.filterwarnings("ignore")
RAIZ = Path(__file__).resolve().parents[2]
PASTA = Path(__file__).resolve().parent
SAIDA_JS = RAIZ / "slides/lab06/recursos/dados_lab06.js"

UNIVERSO = ["PETR4", "PETR3", "PRIO3", "VALE3", "BRAP4", "CSNA3", "GGBR4", "GOAU4", "USIM5", "SUZB3", "KLBN11",
            "ITUB4", "ITSA4", "BBDC4", "BBDC3", "BBAS3", "SANB11", "BPAC11", "B3SA3", "ABEV3", "WEGE3", "EGIE3",
            "TAEE11", "CMIG4", "SBSP3", "EQTL3", "RENT3", "LREN3", "RADL3", "VIVT3", "TIMS3"]
INICIO, FIM = "2018-01-01", "2026-12-04"

# janelas da estratégia de pares: formação (estimação) e negociação (fora da amostra)
FORMACAO = ("2023-07-01", "2025-06-30")
NEGOCIACAO = ("2025-07-01", "2026-12-03")
ENTRADA, SAIDA, STOP = 2.0, 0.5, 3.5


def baixar():
    import yfinance as yf
    from bcb import sgs
    p = yf.download([u + ".SA" for u in UNIVERSO] + ["^BVSP"], start=INICIO, end=FIM,
                    auto_adjust=True, progress=False)["Close"]
    p.columns = [c.replace(".SA", "").replace("^BVSP", "IBOV") for c in p.columns]
    p.round(4).to_csv(PASTA / "precos_b3.csv")
    m = sgs.get({"ipca": 433, "selic": 4189, "cambio": 3698}, start="2005-01-01")
    m.dropna().to_csv(PASTA / "macro.csv")


def backtest(lp, a, b, f, t, ent=ENTRADA, sai=SAIDA, stop=STOP):
    """Engle-Granger na formação e regras de z-score fora da amostra.

    Depois de um stop, só volta a operar quando o z-score retorna para dentro das bandas de entrada.
    """
    df = lp.loc[f[0]:f[1], [a, b]].dropna()
    dt = lp.loc[t[0]:t[1], [a, b]].dropna()
    _, pv, _ = coint(df[a], df[b])
    m = sm.OLS(df[a], sm.add_constant(df[b])).fit()
    th, c = m.params[b], m.params["const"]
    s_f = df[a] - th * df[b] - c
    mu, sd = s_f.mean(), s_f.std()
    adf_stat = adfuller(s_f, maxlag=1, autolag=None)[0]
    s_t = dt[a] - th * dt[b] - c
    z_f = (s_f - mu) / sd
    z_t = (s_t - mu) / sd
    pos, bloqueado, posv = 0, False, []
    for zz in z_t:
        if bloqueado and abs(zz) < ent:
            bloqueado = False
        if pos == 0 and not bloqueado:
            if zz > ent:
                pos = -1
            elif zz < -ent:
                pos = 1
        elif pos != 0:
            if abs(zz) < sai:
                pos = 0
            elif abs(zz) > stop:
                pos, bloqueado = 0, True
        posv.append(pos)
    posv = pd.Series(posv, index=z_t.index)
    # a posição decidida no fechamento de t rende de t para t + 1
    ret = posv.shift(1).fillna(0) * (dt[a].diff() - th * dt[b].diff()).fillna(0)
    return dict(pv=pv, theta=th, adf=adf_stat, z_f=z_f, z_t=z_t, pos=posv, ret=ret,
                n_ops=int((posv.diff().fillna(posv) != 0).sum()))


def sharpe(r):
    return np.sqrt(252) * r.mean() / r.std() if r.std() > 0 else 0.0


def main():
    if "--baixar" in sys.argv or not (PASTA / "precos_b3.csv").exists():
        baixar()
    p = pd.read_csv(PASTA / "precos_b3.csv", index_col=0, parse_dates=True)
    lp = np.log(p)
    mac = pd.read_csv(PASTA / "macro.csv", index_col=0, parse_dates=True)
    D = {}

    # ---- 1. pares com correlação alta: PETR4 x PETR3 ----------------------------
    x = lp.loc["2019":, ["PETR4", "PETR3"]].dropna()
    D["petr"] = dict(corr_nivel=float(x.corr().iloc[0, 1]), p_coint=float(coint(x["PETR4"], x["PETR3"])[1]),
                     datas=[d.strftime("%Y-%m") for d in x.index[::21]],
                     razao=(np.exp(x["PETR4"] - x["PETR3"]))[::21].round(4).tolist())

    # ---- 2. VAR: IPCA, Selic e câmbio (mensal) ------------------------------------
    # Ordem de Cholesky da variável mais lenta para a mais rápida: IPCA, Selic, câmbio.
    # Assim o câmbio reage a tudo no mesmo mês, e o IPCA só responde ao câmbio a partir do mês seguinte.
    v = pd.DataFrame({"ipca": mac["ipca"], "dselic": mac["selic"].diff(),
                      "cambio": 100 * np.log(mac["cambio"]).diff()}).dropna().loc["2010":]
    res = VAR(v).fit(maxlags=12, ic="aic")
    k = res.k_ar
    irf = res.irf(12)
    # intervalo de 90% pelo erro padrão assintótico da resposta ortogonalizada
    ep = irf.stderr(orth=True)
    lo, hi = irf.orth_irfs - 1.645 * ep, irf.orth_irfs + 1.645 * ep
    g1 = res.test_causality("ipca", ["cambio"], kind="f")
    g2 = res.test_causality("cambio", ["ipca"], kind="f")
    # sensibilidade do teste de Granger ao início da amostra
    sens = []
    for ini in ["2008", "2010", "2012", "2014"]:
        rr = VAR(v.reindex(v.index) if ini == "2010" else
                 pd.DataFrame({"ipca": mac["ipca"], "dselic": mac["selic"].diff(),
                               "cambio": 100 * np.log(mac["cambio"]).diff()}).dropna().loc[ini:]).fit(maxlags=12, ic="aic")
        sens.append(dict(inicio=ini, ordem=int(rr.k_ar), p=float(rr.test_causality("ipca", ["cambio"], kind="f").pvalue)))
    D["var"] = dict(
        inicio=v.index.min().strftime("%m/%Y"), fim=v.index.max().strftime("%m/%Y"), n=len(v), ordem=int(k),
        datas=[d.strftime("%Y-%m") for d in v.index],
        cambio=v["cambio"].round(3).tolist(), ipca=v["ipca"].round(3).tolist(), dselic=v["dselic"].round(3).tolist(),
        nivel_cambio=mac["cambio"].reindex(v.index).round(4).tolist(),
        granger_cambio_ipca=dict(F=float(g1.test_statistic), p=float(g1.pvalue)),
        granger_ipca_cambio=dict(F=float(g2.test_statistic), p=float(g2.pvalue)),
        sensibilidade=sens,
        # resposta do IPCA (p.p. ao mês) a um choque de 1 desvio padrão no câmbio
        dp_choque=float(np.sqrt(res.sigma_u.iloc[2, 2])),
        irf_ipca=irf.orth_irfs[:, 0, 2].round(4).tolist(),
        irf_lo=lo[:, 0, 2].round(4).tolist(), irf_hi=hi[:, 0, 2].round(4).tolist(),
        irf_cambio=irf.orth_irfs[:, 2, 2].round(4).tolist(),
        irf_acum=np.cumsum(irf.orth_irfs[:, 0, 2]).round(4).tolist(),
    )
    v.to_csv(PASTA / "var_macro.csv")

    # ---- 3. pares: Engle-Granger, z-score e backtest -----------------------------
    D["janelas"] = dict(formacao=FORMACAO, negociacao=NEGOCIACAO, entrada=ENTRADA, saida=SAIDA, stop=STOP)
    D["pares"] = {}
    for a, b in [("VALE3", "BRAP4"), ("GGBR4", "GOAU4")]:
        r = backtest(lp, a, b, FORMACAO, NEGOCIACAO)
        idx_f, idx_t = r["z_f"].index, r["z_t"].index
        dz = r["z_t"].abs().idxmax()
        alta_a = float(100 * (p.loc[dz, a] / p.loc[idx_t[0], a] - 1))
        alta_b = float(100 * (p.loc[dz, b] / p.loc[idx_t[0], b] - 1))
        D["pares"][f"{a}_{b}"] = dict(
            a=a, b=b, p=float(r["pv"]), theta=float(r["theta"]),
            # o mesmo teste com os papéis trocados (b regredido em a)
            p_inv=float(coint(lp.loc[FORMACAO[0]:FORMACAO[1], b].dropna(), lp.loc[FORMACAO[0]:FORMACAO[1], a].dropna())[1]), adf=float(r["adf"]), n_ops=r["n_ops"],
            datas_f=[d.strftime("%Y-%m-%d") for d in idx_f], z_f=r["z_f"].round(3).tolist(),
            datas_t=[d.strftime("%Y-%m-%d") for d in idx_t], z_t=r["z_t"].round(3).tolist(),
            pos=r["pos"].astype(int).tolist(), pnl=(100 * r["ret"].cumsum()).round(3).tolist(),
            pa_f=(100 * (lp.loc[idx_f, a] - lp.loc[idx_f[0], a])).round(2).tolist(),
            pb_f=(100 * (lp.loc[idx_f, b] - lp.loc[idx_f[0], b])).round(2).tolist(),
            ret_total=float(100 * r["ret"].sum()), z_max=float(r["z_t"].abs().max()),
            data_zmax=dz.strftime("%d/%m/%Y"), i_zmax=int(list(idx_t).index(dz)),
            alta_a=alta_a, alta_b=alta_b,
            # quanto o spread anda se os dois sobem juntos o mesmo tanto (em desvios padrão da formação)
            sd_spread=float((lp.loc[idx_f, a] - r["theta"] * lp.loc[idx_f, b]).std()),
        )

    # ---- 4. varredura de todos os pares -------------------------------------------
    # ordem alfabética, a mesma do notebook: o teste de Engle-Granger não é simétrico
    # (regredir A em B dá um valor-p diferente de regredir B em A)
    cols = sorted(c for c in UNIVERSO if c in lp.columns and lp[c].loc[FORMACAO[0]:].notna().mean() > 0.95)
    linhas = []
    for a, b in itertools.combinations(cols, 2):
        f = lp.loc[FORMACAO[0]:FORMACAO[1], [a, b]].dropna()
        t = lp.loc[NEGOCIACAO[0]:NEGOCIACAO[1], [a, b]].dropna()
        linhas.append((a, b, float(coint(f[a], f[b])[1]), float(coint(t[a], t[b])[1])))
    vv = pd.DataFrame(linhas, columns=["a", "b", "p_form", "p_teste"])
    vv.to_csv(PASTA / "varredura_pares.csv", index=False)
    top = vv.sort_values("p_form").head(5)
    D["varredura"] = dict(n=len(vv), n_ativos=len(cols), p_form=vv["p_form"].round(4).tolist(),
                          p_teste=vv["p_teste"].round(4).tolist(),
                          n_sig=int((vv.p_form < 0.05).sum()), n_esperado=round(0.05 * len(vv), 1),
                          n_sobrevive=int(((vv.p_form < 0.05) & (vv.p_teste < 0.05)).sum()),
                          top=[f"{r.a} × {r.b}" for r in top.itertuples()], top_p=top["p_form"].round(3).tolist())

    # ---- 5. overfitting de backtest: cruzamento de médias móveis no Ibovespa -------------
    ib = p["IBOV"].dropna()
    r_ib = ib.pct_change().fillna(0)
    IS, OOS = ("2019-01-01", "2023-12-31"), ("2024-01-01", "2026-12-03")
    grade = []
    for curta in range(3, 61, 3):
        for longa in range(20, 241, 10):
            if longa <= curta * 2:
                continue
            sinal = (ib.rolling(curta).mean() > ib.rolling(longa).mean()).astype(float).shift(1)
            rr = sinal * r_ib
            grade.append((curta, longa, sharpe(rr.loc[IS[0]:IS[1]]), sharpe(rr.loc[OOS[0]:OOS[1]])))
    gg = pd.DataFrame(grade, columns=["curta", "longa", "sharpe_is", "sharpe_oos"])
    gg.to_csv(PASTA / "grade_medias_moveis.csv", index=False)
    melhor = gg.loc[gg.sharpe_is.idxmax()]
    D["overfit"] = dict(n=len(gg), sharpe_is=gg.sharpe_is.round(3).tolist(), sharpe_oos=gg.sharpe_oos.round(3).tolist(),
                        melhor=dict(curta=int(melhor.curta), longa=int(melhor.longa), sis=float(melhor.sharpe_is),
                                    soos=float(melhor.sharpe_oos)),
                        ibov_is=sharpe(r_ib.loc[IS[0]:IS[1]]), ibov_oos=sharpe(r_ib.loc[OOS[0]:OOS[1]]),
                        corr=float(gg[["sharpe_is", "sharpe_oos"]].corr().iloc[0, 1]),
                        rank_oos=int((gg.sharpe_oos > melhor.sharpe_oos).sum() + 1),
                        is_=IS, oos=OOS)

    def limpar(o):
        if isinstance(o, dict):
            return {k: limpar(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [limpar(v) for v in o]
        if isinstance(o, (np.floating, float)):
            return None if not np.isfinite(o) else round(float(o), 4)
        if isinstance(o, np.integer):
            return int(o)
        return o

    # cópia em JSON para a página interativa (labs/lab06-topicos-avancados.qmd)
    (PASTA / "dados_lab06.json").write_text(json.dumps(limpar(D), ensure_ascii=False), encoding="utf-8")
    SAIDA_JS.parent.mkdir(parents=True, exist_ok=True)
    SAIDA_JS.write_text("/* Gerado por complementar/lab06/gerar_dados.py. Não edite à mão. */\n"
                        f"window.DADOS_LAB06 = {json.dumps(limpar(D), ensure_ascii=False)};\n", encoding="utf-8")

    # resumo para conferência
    sys.stdout.reconfigure(encoding="utf-8")
    print("PETR4 x PETR3:", D["petr"]["corr_nivel"], D["petr"]["p_coint"])
    vr = D["var"]
    print("VAR", vr["inicio"], vr["fim"], "ordem", vr["ordem"], "granger c->i", vr["granger_cambio_ipca"],
          "i->c", vr["granger_ipca_cambio"], "dp choque", vr["dp_choque"], "sens", vr["sensibilidade"])
    print("IRF ipca", np.round(vr["irf_ipca"], 3), "lo", np.round(vr["irf_lo"], 3), "hi", np.round(vr["irf_hi"], 3),
          "acum12", vr["irf_acum"][-1])
    for kk, pp in D["pares"].items():
        print(kk, {q: pp[q] for q in ["p", "theta", "adf", "n_ops", "ret_total", "z_max", "data_zmax"]})
    print("varredura", {q: D["varredura"][q] for q in ["n", "n_ativos", "n_sig", "n_esperado", "n_sobrevive", "top", "top_p"]})
    print("overfit", {q: D["overfit"][q] for q in ["n", "melhor", "ibov_is", "ibov_oos", "corr", "rank_oos"]})
    print("tamanho js", SAIDA_JS.stat().st_size)


if __name__ == "__main__":
    main()
