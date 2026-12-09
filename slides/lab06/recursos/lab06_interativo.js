/*
 * Slides interativos do Lab 6 (tópicos avançados), com GSAP.
 * Mesmo esquema do Lab 2: cada slide com animação tem fragmentos vazios
 * `.passo`, e a função `cena(k, anim)` do slide redesenha o estado com k passos
 * visíveis. Nas caixas `.legendas`, aparece o filho de índice k.
 *
 * Números reais (VAR, pares, varredura, médias móveis) vêm de
 * recursos/dados_lab06.js, gerado por complementar/lab06/gerar_dados.py.
 * As cenas simuladas (regressão espúria, VAR(1), cointegração, regras) usam
 * semente fixa e dizem que são simuladas.
 */
(function () {
  "use strict";

  const NS = "http://www.w3.org/2000/svg";
  const D = window.DADOS_LAB06;

  /* ---------- utilitários ---------------------------------------------- */

  function el(tag, attrs, pai) {
    const n = document.createElementNS(NS, tag);
    for (const k in attrs || {}) n.setAttribute(k, attrs[k]);
    if (pai) pai.appendChild(n);
    return n;
  }
  function texto(pai, x, y, t, attrs) {
    const n = el("text", Object.assign({ x, y }, attrs || {}), pai);
    n.textContent = t;
    return n;
  }
  const escala = (d0, d1, r0, r1) => (v) => r0 + ((v - d0) / (d1 - d0)) * (r1 - r0);
  function num(v, casas = 0) {
    return Number(v).toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
  }
  const $ = (s, r) => (r || document).querySelector(s);
  const DUR = 0.45;

  function gerador(semente) {
    let a = semente >>> 0;
    const u = () => {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    const normal = () => {
      let x = 0;
      while (x === 0) x = u();
      return Math.sqrt(-2 * Math.log(x)) * Math.cos(2 * Math.PI * u());
    };
    return { u, normal };
  }

  function caminho(xs, ys) {
    return xs.map((x, i) => `${i ? "L" : "M"}${x.toFixed(1)},${ys[i].toFixed(1)}`).join("");
  }
  function marcas(a, b, n = 5) {
    const bruto = (b - a) / n;
    const pot = 10 ** Math.floor(Math.log10(bruto));
    const st = [1, 2, 5, 10].map((k) => k * pot).find((v) => v >= bruto * 0.999);
    const out = [];
    for (let v = Math.ceil(a / st - 1e-9) * st; v <= b + 1e-9; v += st) out.push(+v.toFixed(10));
    return out;
  }
  function eixoY(g, sy, y0, y1, x, x1, n = 4, casas = 0, sufixo = "") {
    for (const v of marcas(y0, y1, n)) {
      el("line", { x1: x, x2: x1, y1: sy(v), y2: sy(v), class: "grade-linha" }, g);
      texto(g, x - 8, sy(v) + 5, num(v, casas) + sufixo, { "text-anchor": "end", class: "rotulo-eixo" });
    }
  }
  function ponta(svg, id, cls) {
    const mk = el("marker", { id, viewBox: "0 0 10 10", refX: 8, refY: 5, markerWidth: 6, markerHeight: 6,
                              orient: "auto-start-reverse" }, el("defs", {}, svg));
    el("path", { d: "M0,0 L10,5 L0,10 Z", class: cls }, mk);
    return `url(#${id})`;
  }
  function vis(alvo, on, anim, extra) {
    if (!alvo) return;
    gsap.to(alvo, Object.assign({ autoAlpha: on ? 1 : 0, duration: anim ? DUR : 0, overwrite: "auto" }, extra || {}));
  }
  function opac(alvo, o, anim) {
    if (alvo) gsap.to(alvo, { opacity: o, duration: anim ? DUR : 0, overwrite: "auto" });
  }
  function tracar(path, dur = 1.4) {
    const L = path.getTotalLength();
    gsap.fromTo(path, { strokeDasharray: L, strokeDashoffset: L },
                { strokeDashoffset: 0, duration: dur, ease: "power1.inOut",
                  onComplete: () => gsap.set(path, { clearProps: "strokeDasharray,strokeDashoffset" }) });
  }
  function modos(id, f) {
    const caixa = $(`#${id}`);
    if (!caixa) return null;
    const bs = [...caixa.querySelectorAll("button")];
    const estado = { v: (bs.find((b) => b.classList.contains("ativo")) || bs[0]).dataset.modo };
    bs.forEach((b) => {
      b.addEventListener("click", () => {
        b.blur(); // as setas voltam a passar slide
        estado.v = b.dataset.modo;
        bs.forEach((o) => o.classList.toggle("ativo", o === b));
        f(true);
      });
    });
    estado.escolher = (m) => {
      estado.v = m;
      bs.forEach((o) => o.classList.toggle("ativo", o.dataset.modo === m));
    };
    return estado;
  }
  function controle(id, fmt, f) {
    const inp = $(`#${id}`), saida = $(`#${id}-v`);
    if (!inp) return null;
    inp.addEventListener("keydown", (e) => e.stopPropagation()); // as setas movem o controle, e não o slide
    const mostra = () => { if (saida) saida.textContent = fmt(+inp.value); };
    inp.addEventListener("input", () => { mostra(); f(false); });
    mostra();
    return { inp, mostra, get v() { return +inp.value; }, set v(x) { inp.value = x; mostra(); } };
  }
  function secao(caixa) { return caixa && caixa.closest("section"); }
  function cena(caixa, f) { const s = secao(caixa); if (s) s._cena = f; }
  function novoSvg(caixa, W, H) {
    return el("svg", { viewBox: `0 0 ${W} ${H}`, class: "grafico-svg" }, caixa);
  }
  function ols(x, y) {
    const n = x.length;
    const mx = x.reduce((a, b) => a + b, 0) / n, my = y.reduce((a, b) => a + b, 0) / n;
    let sxx = 0, sxy = 0, syy = 0;
    for (let i = 0; i < n; i++) {
      sxx += (x[i] - mx) ** 2; sxy += (x[i] - mx) * (y[i] - my); syy += (y[i] - my) ** 2;
    }
    const b = sxy / sxx, a = my - b * mx;
    const res = y.map((v, i) => v - a - b * x[i]);
    const sse = res.reduce((s, r) => s + r * r, 0);
    return { a, b, res, r2: 1 - sse / syy, t: b / Math.sqrt(sse / (n - 2) / sxx) };
  }
  function eixoDatas(g, datas, sx, y, passoAnos = 1) {
    let ult = null;
    datas.forEach((d, i) => {
      const ano = +d.slice(0, 4);
      if (ano !== ult && ano % passoAnos === 0) {
        texto(g, sx(i), y, String(ano), { class: "rotulo-eixo", "text-anchor": "middle" });
        ult = ano;
      } else if (ano !== ult) ult = ano;
    });
  }
  /* preenche os números do markdown: <span data-dado="var.ordem" data-casas="0"> */
  function montarNumeros() {
    const pega = (p) => p.split(".").reduce((o, k) => (o == null ? o : o[k]), D);
    document.querySelectorAll("[data-dado]").forEach((n) => {
      let v = pega(n.dataset.dado);
      if (v == null) return;
      if (typeof v === "number") {
        if (n.dataset.mult) v *= +n.dataset.mult;
        if (n.dataset.abs) v = Math.abs(v);
        v = num(v, n.dataset.casas == null ? 2 : +n.dataset.casas);
      } else if (/^\d{4}-\d{2}-\d{2}$/.test(v)) {
        v = `${v.slice(8, 10)}/${v.slice(5, 7)}/${v.slice(0, 4)}`;
      }
      n.textContent = v;
      n.classList.add("dado");
    });
  }

  /* ====================================================================== */
  /* 1. Regressão espúria (simulada)                                         */
  /* ====================================================================== */

  function montarEspuria() {
    const caixa = $("#g-espuria");
    if (!caixa) return;
    const W = 760, H = 500, n = 250;
    const svg = novoSvg(caixa, W, H);
    const L = { x0: 50, x1: 360, y0: 40, y1: 450 }, R = { x0: 430, x1: 740, y0: 40, y1: 450 };
    const gT = el("g", {}, svg), gD = el("g", {}, svg), gH = el("g", {}, svg);
    texto(gT, L.x0, 22, "as duas séries no tempo", { class: "anot fraco" });
    el("line", { x1: L.x0, x2: L.x1, y1: L.y1, y2: L.y1, class: "eixo" }, gT);
    const gSerie = el("g", {}, gT), gRes = el("g", {}, gT), gDIn = el("g", {}, gD);
    texto(gD, R.x0, 22, "uma contra a outra", { class: "anot fraco" });

    function par(seed) {
      const g = gerador(seed), x = [0], y = [0];
      for (let t = 1; t < n; t++) { x.push(x[t - 1] + g.normal()); y.push(y[t - 1] + g.normal()); }
      return { x, y };
    }
    let seed = 11, est;
    function desenharPar() {
      gSerie.innerHTML = ""; gRes.innerHTML = ""; gDIn.innerHTML = "";
      const { x, y } = par(seed);
      est = ols(x, y);
      const tudo = x.concat(y, est.res);
      const lo = Math.min(...tudo), hi = Math.max(...tudo);
      const sx = escala(0, n - 1, L.x0, L.x1), sy = escala(lo, hi, L.y1 - 10, L.y0 + 10);
      el("path", { d: caminho(x.map((_, i) => sx(i)), x.map(sy)), class: "linha-a" }, gSerie);
      el("path", { d: caminho(y.map((_, i) => sx(i)), y.map(sy)), class: "linha-b" }, gSerie);
      texto(gSerie, L.x1 + 6, sy(x[n - 1]) + 5, "X", { class: "anot c-azul" });
      texto(gSerie, L.x1 + 6, sy(y[n - 1]) + 5, "Y", { class: "anot c-laranja" });
      el("line", { x1: L.x0, x2: L.x1, y1: sy(0), y2: sy(0), class: "linha-ref" }, gRes);
      el("path", { d: caminho(est.res.map((_, i) => sx(i)), est.res.map(sy)), class: "linha-spread" }, gRes);
      texto(gRes, L.x1 - 4, L.y0 + 18, "resíduo da regressão", { class: "anot c-roxo", "text-anchor": "end" });
      const qx = escala(Math.min(...x), Math.max(...x), R.x0 + 10, R.x1 - 10);
      const qy = escala(Math.min(...y), Math.max(...y), R.y1 - 10, R.y0 + 50);
      x.forEach((v, i) => el("circle", { cx: qx(v), cy: qy(y[i]), r: 3, class: "ponto-roxo" }, gDIn));
      const xa = Math.min(...x), xb = Math.max(...x);
      el("line", { x1: qx(xa), x2: qx(xb), y1: qy(est.a + est.b * xa), y2: qy(est.a + est.b * xb), class: "reta-ols" }, gDIn);
      texto(gDIn, R.x0, R.y0 + 22, `R² = ${num(est.r2, 2)}   ·   t = ${num(est.t, 1)}`, { class: "anot forte c-marca" });
      texto(gDIn, (R.x0 + R.x1) / 2, R.y1 + 26, "X", { class: "titulo-eixo", "text-anchor": "middle" });
      texto(gDIn, R.x0 - 12, (R.y0 + R.y1) / 2, "Y", { class: "titulo-eixo", "text-anchor": "end" });
      const s = $("#esp-par");
      if (s) s.textContent = `par sorteado com semente ${seed}: R² = ${num(est.r2, 2)}, t = ${num(est.t, 1)}`;
    }

    // 500 pares independentes, n = 250: distribuição do |t| da inclinação
    const ts = [];
    for (let s = 1000; s < 1500; s++) {
      const { x, y } = par(s);
      ts.push(Math.abs(ols(x, y).t));
    }
    const sig = ts.filter((t) => t > 1.96).length / ts.length;
    const lim = 40, larg = 2, nb = lim / larg;
    const cont = new Array(nb).fill(0);
    ts.forEach((t) => { cont[Math.min(nb - 1, Math.floor(t / larg))]++; });
    const hx = escala(0, lim, R.x0 + 10, R.x1), hy = escala(0, Math.max(...cont), R.y1, R.y0 + 70);
    el("line", { x1: R.x0, x2: R.x1, y1: R.y1, y2: R.y1, class: "eixo" }, gH);
    cont.forEach((c, i) => el("rect", { x: hx(i * larg) + 1, width: hx(larg) - hx(0) - 2, y: hy(c), height: R.y1 - hy(c),
                                        class: `histo${i * larg >= 2 ? " fora" : ""}` }, gH));
    [0, 10, 20, 30, 40].forEach((v) => texto(gH, hx(v), R.y1 + 20, v === 40 ? "40+" : String(v), { class: "rotulo-eixo", "text-anchor": "middle" }));
    texto(gH, (R.x0 + R.x1) / 2, R.y1 + 42, "|t| da inclinação em 500 pares independentes", { class: "titulo-eixo", "text-anchor": "middle" });
    el("line", { x1: hx(1.96), x2: hx(1.96), y1: R.y0 + 60, y2: R.y1, class: "linha-ref" }, gH);
    texto(gH, R.x0, R.y0 + 22, `${num(100 * sig, 0)}% dos pares: |t| > 1,96`, { class: "anot forte c-marca" });
    texto(gH, R.x0, R.y0 + 46, "deveriam ser 5%", { class: "anot fraco" });
    const sp = $("#esp-pct");
    if (sp) sp.textContent = num(100 * sig, 0);

    desenharPar();
    const b = $("#esp-novo");
    if (b) b.addEventListener("click", () => { b.blur(); seed += 1; desenharPar(); cenaAt(atual, true); });
    let atual = 0;
    function cenaAt(k, anim) {
      atual = k;
      opac(gSerie, k >= 2 ? 0.22 : 1, anim);
      vis(gRes, k >= 2, anim);
      vis(gD, k >= 1 && k < 3, anim);
      vis(gH, k >= 3, anim);
    }
    cena(caixa, cenaAt);
  }

  /* razão PETR4 / PETR3 (resposta do quiz) */
  function montarPetr() {
    const caixa = $("#g-petr");
    if (!caixa) return;
    const P = D.petr, W = 620, H = 150, x0 = 50, x1 = 600, y0 = 20, y1 = 118;
    const svg = novoSvg(caixa, W, H);
    const lo = Math.min(...P.razao), hi = Math.max(...P.razao);
    const sx = escala(0, P.razao.length - 1, x0, x1), sy = escala(lo, hi, y1, y0);
    eixoY(svg, sy, lo, hi, x0, x1, 3, 2);
    el("path", { d: caminho(P.razao.map((_, i) => sx(i)), P.razao.map(sy)), class: "linha-spread" }, svg);
    eixoDatas(svg, P.datas, sx, y1 + 22, 2);
    texto(svg, x0, 12, "preço PETR4 / preço PETR3 (ajustados)", { class: "anot pequena fraco" });
  }

  /* ====================================================================== */
  /* 2. VAR com dados do Banco Central                                       */
  /* ====================================================================== */

  function montarMacro() {
    const caixa = $("#g-macro");
    if (!caixa) return;
    const V = D.var, n = V.datas.length;
    const W = 760, H = 520, x0 = 70, x1 = 740;
    const svg = novoSvg(caixa, W, H);
    const sx = escala(0, n - 1, x0, x1);
    const iMax = V.cambio.indexOf(Math.max(...V.cambio));
    const faixa = el("rect", { x: sx(iMax), width: sx(Math.min(n - 1, iMax + 6)) - sx(iMax), y: 18, height: 462, class: "destaque-area" }, svg);
    const rotF = texto(svg, sx(iMax) + 6, 34, `${V.datas[iMax].slice(5)}/${V.datas[iMax].slice(0, 4)} e 6 meses depois`, { class: "anot pequena" });
    const paineis = [
      { y: V.ipca, nome: "IPCA (% no mês)", cls: "linha-b", t: 20, b: 160 },
      { y: V.dselic, nome: "variação da Selic (p.p.)", cls: "linha-spread", t: 180, b: 320 },
      { y: V.cambio, nome: "variação do dólar (% no mês)", cls: "linha-a", t: 340, b: 480 },
    ];
    const gs = paineis.map((p) => {
      const g = el("g", {}, svg);
      const lo = Math.min(...p.y), hi = Math.max(...p.y);
      const sy = escala(lo, hi, p.b, p.t + 14);
      el("line", { x1: x0, x2: x1, y1: sy(0), y2: sy(0), class: "linha-ref" }, g);
      el("path", { d: caminho(p.y.map((_, i) => sx(i)), p.y.map(sy)), class: p.cls }, g);
      texto(g, x0, p.t + 4, p.nome, { class: "anot pequena" });
      texto(g, x0 - 8, sy(hi) + 5, num(hi, 1), { class: "rotulo-eixo", "text-anchor": "end" });
      texto(g, x0 - 8, sy(lo) + 5, num(lo, 1), { class: "rotulo-eixo", "text-anchor": "end" });
      return g;
    });
    eixoDatas(svg, V.datas, sx, 504, 2);
    cena(caixa, (k, anim) => {
      gs.forEach((g, i) => opac(g, k === 0 || k === 3 || k === i + 1 ? 1 : 0.25, anim));
      vis(faixa, k >= 3, anim); vis(rotF, k >= 3, anim);
    });
  }

  function montarVarDiag() {
    const caixa = $("#g-vardiag");
    if (!caixa) return;
    const W = 760, H = 400;
    const svg = novoSvg(caixa, W, H);
    const pT = ponta(svg, "pv-t", "seta-cabeca-texto"), pM = ponta(svg, "pv-m", "seta-cabeca-marca"), pR = ponta(svg, "pv-r", "seta-cabeca-roxo");
    const nomes = ["IPCA", "Selic", "dólar"], ys = [90, 200, 310], xa = 150, xb = 560, wn = 150, hn = 56;
    el("rect", { x: xa - wn / 2 - 20, y: 40, width: wn + 40, height: 330, rx: 12, class: "caixa-tempo" }, svg);
    texto(svg, xa, 30, `passado: t − 1 a t − ${D.var.ordem}`, { class: "anot", "text-anchor": "middle" });
    texto(svg, xb, 30, "hoje: t", { class: "anot", "text-anchor": "middle" });
    const gProp = el("g", {}, svg), gCruz = el("g", {}, svg), gCont = el("g", {}, svg);
    ys.forEach((y) => el("line", { x1: xa + wn / 2, y1: y, x2: xb - wn / 2 - 4, y2: y, class: "seta-forte", "marker-end": pT }, gProp));
    ys.forEach((ya, i) => ys.forEach((yb, j) => {
      if (i === j) return;
      el("path", { d: `M${xa + wn / 2},${ya} C${(xa + xb) / 2},${ya} ${(xa + xb) / 2},${yb} ${xb - wn / 2 - 4},${yb}`,
                   class: "seta-cruz", "marker-end": pM }, gCruz);
    }));
    // Cholesky na ordem IPCA, Selic, dólar: cada variável afeta as seguintes no mesmo mês
    [[0, 1], [0, 2], [1, 2]].forEach(([i, j]) => {
      const xr = xb + wn / 2;
      const bojo = 40 + 25 * (j - i);
      el("path", { d: `M${xr},${ys[i] + 8} C${xr + bojo},${ys[i] + 8} ${xr + bojo},${ys[j] - 8} ${xr + 4},${ys[j] - 8}`,
                   class: "seta-contemp", "marker-end": pR }, gCont);
    });
    [xa, xb].forEach((x) => ys.forEach((y, i) => {
      el("rect", { x: x - wn / 2, y: y - hn / 2, width: wn, height: hn, rx: 10, class: "no-var" }, svg);
      texto(svg, x, y + 6, nomes[i], { class: "no-txt", "text-anchor": "middle" });
    }));
    const k = D.var.ordem;
    const tCoef = texto(svg, (xa + xb) / 2, 392, `3 equações × (3 variáveis × ${k} defasagens + constante) = ${3 * (3 * k + 1)} coeficientes`,
                        { class: "anot c-marca", "text-anchor": "middle" });
    // passo 3: os erros do mesmo mês são correlacionados (linhas tracejadas entre os ε)
    const gErro = el("g", {}, svg);
    texto(gErro, xb + wn / 2 + 20, 22, "ε do mesmo mês", { class: "anot pequena c-roxo" });
    [[0, 1], [1, 2]].forEach(([i, j]) => el("line", { x1: xb + wn / 2 + 40, x2: xb + wn / 2 + 40, y1: ys[i] + 14, y2: ys[j] - 14,
                                                       class: "seta-contemp", "stroke-dasharray": "4 6" }, gErro));
    ys.forEach((y) => texto(gErro, xb + wn / 2 + 40, y + 6, "ε", { class: "anot c-roxo", "text-anchor": "middle" }));
    // passo 4: a ordem de Cholesky
    const gOrdem = el("g", {}, svg);
    texto(gOrdem, xb, 362, "ordem escolhida por você (= ordem das colunas)", { class: "anot pequena c-roxo", "text-anchor": "middle" });
    ["1º", "2º", "3º"].forEach((o, i) => texto(gOrdem, xb - wn / 2 + 20, ys[i] + 6, o, { class: "anot pequena c-roxo", "text-anchor": "middle" }));
    cena(caixa, (q, anim) => {
      vis(gProp, q >= 1, anim); vis(gCruz, q >= 2, anim); vis(tCoef, q >= 2, anim);
      vis(gErro, q === 3, anim); vis(gCont, q >= 4, anim); vis(gOrdem, q >= 4, anim);
    });
  }

  function montarGranger() {
    const caixa = $("#g-granger");
    if (!caixa) return;
    const V = D.var, W = 760, H = 300, x0 = 230, x1 = 730;
    const svg = novoSvg(caixa, W, H);
    const sx = escala(0, 1, x0, x1);
    el("line", { x1: x0, x2: x1, y1: 230, y2: 230, class: "eixo" }, svg);
    [0, 0.25, 0.5, 0.75, 1].forEach((v) => texto(svg, sx(v), 252, num(v, 2), { class: "rotulo-eixo", "text-anchor": "middle" }));
    texto(svg, (x0 + x1) / 2, 280, "valor-p do teste F", { class: "titulo-eixo", "text-anchor": "middle" });
    el("line", { x1: sx(0.05), x2: sx(0.05), y1: 30, y2: 230, class: "linha-banda" }, svg);
    texto(svg, sx(0.05) + 6, 34, "5%", { class: "anot pequena c-marca" });
    const linhas = [
      { nome: "dólar → IPCA", r: V.granger_cambio_ipca, y: 80 },
      { nome: "IPCA → dólar", r: V.granger_ipca_cambio, y: 170 },
    ];
    const gs = linhas.map((l) => {
      const g = el("g", {}, svg);
      texto(g, x0 - 14, l.y + 8, l.nome, { class: "anot", "text-anchor": "end" });
      const bar = el("rect", { x: x0, y: l.y - 22, height: 44, width: 0, rx: 4, class: `barra-p${l.r.p < 0.05 ? " sig" : ""}` }, g);
      // rótulo à direita da barra, ou dentro dela quando a barra é longa
      const dentro = sx(l.r.p) > x1 - 190;
      const t = texto(g, dentro ? sx(l.r.p) - 10 : sx(l.r.p) + 10, l.y + 7, `p = ${num(l.r.p, 3)} (F = ${num(l.r.F, 2)})`,
                      dentro ? { class: "anot", "text-anchor": "end", style: "fill:#fff;stroke:none" } : { class: "anot" });
      return { g, bar, w: sx(l.r.p) - x0, t };
    });
    const tb = $("#granger-sens");
    cena(caixa, (k, anim) => {
      gs.forEach((o, i) => {
        const on = k >= i + 1;
        vis(o.g, on, anim);
        gsap.to(o.bar, { attr: { width: on ? Math.max(o.w, 3) : 0 }, duration: anim ? 0.8 : 0, ease: "power2.out" });
      });
      vis(tb, k >= 3, anim);
    });
    if (tb) {
      tb.innerHTML = "<tr><th>amostra começa em</th>" + V.sensibilidade.map((s) => `<td>${s.inicio}</td>`).join("") + "</tr>" +
        "<tr><th>valor-p dólar → IPCA</th>" + V.sensibilidade.map((s) => `<td>${num(s.p, 3)}</td>`).join("") + "</tr>";
    }
  }

  function montarIrf() {
    const caixa = $("#g-irf");
    if (!caixa) return;
    const V = D.var, h = V.irf_ipca.length;
    const W = 760, H = 480, x0 = 80, x1 = 730, y0 = 40, y1 = 420;
    const svg = novoSvg(caixa, W, H);
    const lo = Math.min(...V.irf_lo) - 0.01, hi = Math.max(...V.irf_hi) + 0.01;
    const sx = escala(-0.5, h - 0.5, x0, x1), sy = escala(lo, hi, y1, y0);
    eixoY(svg, sy, lo, hi, x0, x1, 5, 2);
    el("line", { x1: x0, x2: x1, y1: sy(0), y2: sy(0), class: "eixo" }, svg);
    for (let i = 0; i < h; i++) texto(svg, sx(i), y1 + 24, String(i), { class: "rotulo-eixo", "text-anchor": "middle" });
    texto(svg, (x0 + x1) / 2, y1 + 50, "meses depois do choque no dólar", { class: "titulo-eixo", "text-anchor": "middle" });
    texto(svg, x0, 22, "resposta do IPCA (p.p. no mês)", { class: "anot pequena fraco" });
    const xs = V.irf_lo.map((_, i) => sx(i));
    const banda = el("path", { d: caminho(xs, V.irf_hi.map(sy)) + caminho(xs.slice().reverse(), V.irf_lo.slice().reverse().map(sy)).replace("M", "L") + "Z",
                               class: "banda-ic" }, svg);
    const bw = (sx(1) - sx(0)) * 0.55;
    const barras = V.irf_ipca.map((v, i) => el("rect", { x: sx(i) - bw / 2, width: bw, y: sy(0), height: 0, class: "barra-irf" }, svg));
    const pico = V.irf_ipca.indexOf(Math.max(...V.irf_ipca));
    const tPico = texto(svg, sx(pico) + bw, sy(V.irf_ipca[pico]) - 8, `pico no mês ${pico}: ${num(V.irf_ipca[pico], 2)} p.p.`, { class: "anot c-laranja" });
    const tAc = texto(svg, x1, y0 + 10, `acumulado em 12 meses: ${num(V.irf_acum[V.irf_acum.length - 1], 2)} p.p.`, { class: "anot forte", "text-anchor": "end" });
    const tChoque = texto(svg, sx(0) + 8, y0 + 10, `choque: dólar ${num(V.dp_choque, 1)}% acima do esperado`, { class: "anot c-azul" });
    cena(caixa, (k, anim) => {
      barras.forEach((b, i) => {
        const v = V.irf_ipca[i], on = k >= 1;
        gsap.to(b, { attr: { y: on ? Math.min(sy(v), sy(0)) : sy(0), height: on ? Math.abs(sy(v) - sy(0)) : 0 },
                     duration: anim ? 0.35 : 0, delay: anim && on ? i * 0.12 : 0, ease: "power2.out", overwrite: true });
      });
      vis(tPico, k >= 1, anim, { delay: anim ? 1.4 : 0 });
      vis(banda, k >= 2, anim); vis(tAc, k >= 3, anim);
      vis(tChoque, true, false);
    });
  }

  function montarSimVar() {
    const caixa = $("#g-simvar");
    if (!caixa) return;
    const W = 760, H = 440, x0 = 50, x1 = 740;
    const svg = novoSvg(caixa, W, H);
    const n = 120, H1 = { t: 24, b: 200 }, H2 = { t: 262, b: 430 };
    const g = gerador(5), e = [];
    for (let t = 0; t < n; t++) e.push([g.normal(), g.normal()]);
    texto(svg, x0, 16, "simulação: y₁ (azul) e y₂ (laranja)", { class: "anot pequena fraco" });
    texto(svg, x0, 248, "resposta de y₂ a um choque de 1 em y₁", { class: "anot pequena fraco" });
    const pa = el("path", { class: "linha-a" }, svg), pb = el("path", { class: "linha-b" }, svg);
    const zero2 = el("line", { x1: x0, x2: x1, class: "linha-ref" }, svg);
    const pirf = el("path", { class: "linha-marca" }, svg), pirf1 = el("path", { class: "linha-fraca" }, svg);
    const rot = texto(svg, x1, 248, "", { class: "anot", "text-anchor": "end" });
    const ids = ["sv11", "sv12", "sv21", "sv22"];
    const cs = ids.map((id) => controle(id, (v) => num(v, 2), () => desenhar()));
    const regra = $("#sv-regra");
    function desenhar() {
      const [a11, a12, a21, a22] = cs.map((c) => c.v);
      const y = [[0, 0]];
      for (let t = 1; t < n; t++) {
        const [p1, p2] = y[t - 1];
        y.push([a11 * p1 + a12 * p2 + e[t][0], a21 * p1 + a22 * p2 + e[t][1]]);
      }
      const tudo = y.flat().filter(Number.isFinite);
      let lo = Math.min(...tudo), hi = Math.max(...tudo);
      if (hi - lo < 1) { lo -= 1; hi += 1; }
      const sx = escala(0, n - 1, x0, x1), sy = escala(lo, hi, H1.b, H1.t);
      pa.setAttribute("d", caminho(y.map((_, i) => sx(i)), y.map((v) => sy(v[0]))));
      pb.setAttribute("d", caminho(y.map((_, i) => sx(i)), y.map((v) => sy(v[1]))));
      // resposta ao impulso: Φ^h aplicado ao choque (1, 0)
      const hmax = 20, r = [[1, 0]];
      for (let s = 1; s <= hmax; s++) {
        const [p1, p2] = r[s - 1];
        r.push([a11 * p1 + a12 * p2, a21 * p1 + a22 * p2]);
      }
      const rr = r.flat();
      const l2 = Math.min(0, ...rr), h2 = Math.max(1, ...rr);
      const sx2 = escala(0, hmax, x0, x1), sy2 = escala(l2, h2, H2.b, H2.t);
      zero2.setAttribute("y1", sy2(0)); zero2.setAttribute("y2", sy2(0));
      pirf.setAttribute("d", caminho(r.map((_, i) => sx2(i)), r.map((v) => sy2(v[1]))));
      pirf1.setAttribute("d", caminho(r.map((_, i) => sx2(i)), r.map((v) => sy2(v[0]))));
      // estabilidade: maior autovalor em módulo
      const tr = a11 + a22, det = a11 * a22 - a12 * a21, disc = tr * tr / 4 - det;
      const mod = disc >= 0 ? Math.max(Math.abs(tr / 2 + Math.sqrt(disc)), Math.abs(tr / 2 - Math.sqrt(disc))) : Math.sqrt(det);
      rot.textContent = `pico da resposta: ${num(Math.max(...r.map((v) => Math.abs(v[1]))), 2)}`;
      if (regra) {
        const ok = mod < 1;
        regra.className = `regra-viva${ok ? " ok" : ""}`;
        regra.innerHTML = ok
          ? `<b>Estável:</b> maior autovalor de Φ em módulo = ${num(mod, 2)} &lt; 1. O choque se dissipa.`
          : `<b>Explosivo:</b> maior autovalor de Φ em módulo = ${num(mod, 2)} ≥ 1. O choque nunca some: o VAR em nível não faz sentido.`;
      }
    }
    const PRESETS = [[0.5, 0, 0, 0.5], [0.5, 0, 0.4, 0.5], [1.02, 0, 0.4, 0.5], [0.5, 0, 0.4, 0.95]];
    cena(caixa, (k) => {
      const p = PRESETS[Math.min(k, PRESETS.length - 1)];
      cs.forEach((c, i) => { c.v = p[i]; });
      desenhar();
    });
  }

  /* ====================================================================== */
  /* 3. Cointegração e pair trading                                          */
  /* ====================================================================== */

  function montarCoint() {
    const caixa = $("#g-coint");
    if (!caixa) return;
    const W = 760, H = 470, x0 = 50, x1 = 740, n = 300;
    const svg = novoSvg(caixa, W, H);
    const g = gerador(77), ex = [], ey = [];
    for (let t = 0; t < n; t++) { ex.push(g.normal()); ey.push(g.normal()); }
    texto(svg, x0, 16, "simulação: X (azul) e Y (laranja)", { class: "anot pequena fraco" });
    texto(svg, x0, 262, "spread: Y − X", { class: "anot pequena c-roxo" });
    const pa = el("path", { class: "linha-a" }, svg), pb = el("path", { class: "linha-b" }, svg);
    const banda = el("rect", { x: x0, width: x1 - x0, class: "banda" }, svg);
    const zero = el("line", { x1: x0, x2: x1, class: "linha-ref" }, svg);
    const ps = el("path", { class: "linha-spread" }, svg);
    const regra = $("#co-regra");
    let modo;
    const alfa = controle("co-alfa", (v) => num(v, 2), () => desenhar(false));
    function desenhar(anim) {
      const a = alfa.v, x = [50], y = [50];
      for (let t = 1; t < n; t++) {
        x.push(x[t - 1] + ex[t]);
        if (modo.v === "coint") y.push(y[t - 1] - a * (y[t - 1] - x[t - 1]) + ey[t]);   // correção de erros
        else y.push(y[t - 1] + 0.8 * ex[t] + 0.6 * ey[t]);                          // só correlacionadas
      }
      const s = y.map((v, i) => v - x[i]);
      const tudo = x.concat(y), lo = Math.min(...tudo), hi = Math.max(...tudo);
      const sx = escala(0, n - 1, x0, x1), sy = escala(lo, hi, 230, 26);
      const ls = Math.max(8, ...s.map(Math.abs)), sy2 = escala(-ls, ls, 460, 272);
      const m = s.reduce((p, q) => p + q, 0) / n, sd = Math.sqrt(s.reduce((p, q) => p + (q - m) ** 2, 0) / n);
      const d = anim ? 0.5 : 0;
      gsap.to(pa, { attr: { d: caminho(x.map((_, i) => sx(i)), x.map(sy)) }, duration: 0 });
      pb.setAttribute("d", caminho(y.map((_, i) => sx(i)), y.map(sy)));
      ps.setAttribute("d", caminho(s.map((_, i) => sx(i)), s.map(sy2)));
      zero.setAttribute("y1", sy2(m)); zero.setAttribute("y2", sy2(m));
      gsap.to(banda, { attr: { y: sy2(m + 2 * sd), height: sy2(m - 2 * sd) - sy2(m + 2 * sd) }, duration: d });
      const r = ols(x.slice(1).map((v, i) => v - x[i]), y.slice(1).map((v, i) => v - y[i]));
      if (regra) {
        const ok = modo.v === "coint";
        regra.className = `regra-viva${ok ? " ok" : ""}`;
        regra.innerHTML = ok
          ? `<b>Cointegradas:</b> o spread volta para a média. Meia-vida de um desvio: ${num(Math.log(0.5) / Math.log(1 - a), 0)} períodos (α = ${num(a, 2)}).`
          : `<b>Só correlacionadas:</b> correlação dos retornos = ${num(Math.sqrt(Math.max(0, r.r2)), 2)}, mas o spread vagueia sem voltar.`;
      }
    }
    modo = modos("co-modos", desenhar);
    const PRE = [["coint", 0.1], ["corr", 0.1], ["coint", 0.02]];
    cena(caixa, (k, anim) => {
      const [m, a] = PRE[Math.min(k, PRE.length - 1)];
      modo.escolher(m); alfa.v = a;
      desenhar(anim);
    });
  }

  /* O β que gira (lousa, inspirada na explicação de Ben Lambert):
     β·x gira até a distância para y ficar constante; o resto y − βx só é
     estacionário para um β. Com dois passeios independentes, nenhum β serve. */
  function montarBeta() {
    const caixa = $("#g-beta"), caixaU = $("#g-beta-u");
    if (!caixa) return;
    const W = 760, H = 470, x0 = 46, x1 = 700, n = 160, BMIN = 0.4, BMAX = 2.6;
    const svg = novoSvg(caixa, W, H);
    svg.classList.add("lousa-svg");
    const filtro = el("filter", { id: "giz", x: "-5%", y: "-5%", width: "110%", height: "110%" }, el("defs", {}, svg));
    el("feTurbulence", { type: "fractalNoise", baseFrequency: "0.8", numOctaves: "2", seed: "3", result: "r" }, filtro);
    el("feDisplacementMap", { in: "SourceGraphic", in2: "r", scale: "2.4", xChannelSelector: "R", yChannelSelector: "G" }, filtro);

    // séries simuladas com semente fixa
    const g = gerador(2013), ex = [], ey = [], eu = [];
    for (let t = 0; t < n; t++) { ex.push(g.normal()); ey.push(g.normal()); eu.push(g.normal()); }
    const X = [4];
    for (let t = 1; t < n; t++) X.push(X[t - 1] + 0.22 + 0.7 * ex[t]);
    const u = [0];
    for (let t = 1; t < n; t++) u.push(0.55 * u[t - 1] + 1.1 * eu[t]);
    const Yi = [10];
    for (let t = 1; t < n; t++) Yi.push(Yi[t - 1] + 0.36 + 1.3 * ey[t]);
    const media = (v) => v.reduce((a, b) => a + b, 0) / v.length;
    const resto = (y, b) => { const r = y.map((v, i) => v - b * X[i]), m = media(r); return r.map((v) => v - m); };
    const df = (r) => ols(r.slice(0, -1), r.slice(1).map((v, i) => v - r[i])).t;  // Dickey-Fuller com constante
    const grade = Array.from({ length: 61 }, (_, i) => BMIN + (i * (BMAX - BMIN)) / 60);
    const SER = {};
    for (const [modo, y] of [["coint", X.map((v, i) => 1.7 * v + 3 + u[i])], ["indep", Yi]]) {
      const b = ols(X, y).b;
      const vari = grade.map((bb) => media(resto(y, bb).map((v) => v * v)));
      let S = 0;
      for (const bb of [b - 0.5, b, b + 0.5]) S = Math.max(S, ...resto(y, bb).map(Math.abs));
      SER[modo] = { y, b, vari, S };
    }
    const vals = [].concat(SER.coint.y, SER.indep.y, X.map((v) => v * BMIN), X.map((v) => v * BMAX));
    const sx = escala(0, n - 1, x0, x1), sy = escala(Math.min(...vals), Math.max(...vals), 244, 40);
    const R0 = 300, R1 = 428, sr = (S) => escala(-S, S, R1, R0);

    // quadro de cima: eixos à mão, y, x e β·x
    el("path", { d: `M${x0},30 L${x0},254 L${x1 + 10},254`, class: "giz giz-eixo" }, svg);
    texto(svg, x1 + 16, 260, "t", { class: "gt" });
    const pY = el("path", { class: "giz giz-y" }, svg), pX = el("path", { class: "giz giz-x" }, svg);
    const tY = texto(svg, 0, 0, "yₜ", { class: "gt gt-y" }), tX = texto(svg, 0, 0, "xₜ", { class: "gt gt-x" });
    const gBX = el("g", {}, svg), gSeg = el("g", {}, gBX);
    const pBX = el("path", { class: "giz giz-bx" }, gBX), tBX = texto(gBX, 0, 0, "β·xₜ", { class: "gt gt-bx" });
    const tBeta = texto(gBX, x0 + 14, 34, "", { class: "gt gt-grande" });
    // quadro de baixo: o que sobra
    const gR = el("g", {}, svg);
    texto(gR, x0, R0 - 12, "o que sobra: yₜ − β·xₜ (centrado)", { class: "gt gt-res" });
    el("line", { x1: x0, x2: x1, y1: (R0 + R1) / 2, y2: (R0 + R1) / 2, class: "giz-ref" }, gR);
    const clip = el("clipPath", { id: "clip-beta" }, el("defs", {}, svg));
    el("rect", { x: x0 - 4, y: R0 - 4, width: x1 - x0 + 8, height: R1 - R0 + 8 }, clip);
    const pR = el("path", { class: "giz giz-res", "clip-path": "url(#clip-beta)" }, gR);
    const tDF = texto(gR, x0, R1 + 34, "", { class: "gt" });

    // curva da variância do resto em função de β
    const U = { W: 380, H: 200, x0: 40, x1: 360, y0: 22, y1: 160 };
    const svgU = caixaU ? novoSvg(caixaU, U.W, U.H) : null;
    let pU, dotU, linU, tU;
    const su = escala(BMIN, BMAX, U.x0, U.x1);
    if (svgU) {
      svgU.classList.add("lousa-svg");
      el("path", { d: `M${U.x0},${U.y0 - 8} L${U.x0},${U.y1} L${U.x1 + 6},${U.y1}`, class: "giz giz-eixo" }, svgU);
      texto(svgU, U.x1 + 4, U.y1 + 26, "β", { class: "gt", "text-anchor": "end" });
      texto(svgU, U.x0 + 8, U.y0 + 2, "variância do resto", { class: "gt gt-peq" });
      pU = el("path", { class: "giz giz-res" }, svgU);
      linU = el("line", { y1: U.y0, y2: U.y1, class: "giz-ref" }, svgU);
      tU = texto(svgU, 0, U.y1 + 24, "", { class: "gt gt-peq gt-bx", "text-anchor": "middle" });
      dotU = el("circle", { r: 7, class: "giz-ponto" }, svgU);
    }

    const st = { modo: "coint", beta: 1 };
    const slider = controle("bt-beta", (v) => num(v, 2), () => desenhar(slider.v));
    function desenharModo() {
      const S = SER[st.modo], y = S.y;
      pY.setAttribute("d", caminho(y.map((_, i) => sx(i)), y.map(sy)));
      pX.setAttribute("d", caminho(X.map((_, i) => sx(i)), X.map(sy)));
      tY.setAttribute("x", x1 + 8); tY.setAttribute("y", sy(y[n - 1]) + 6);
      tX.setAttribute("x", x1 + 8); tX.setAttribute("y", sy(X[n - 1]) + 6);
      if (svgU) {
        const vmax = Math.max(...S.vari), sv = escala(0, vmax, U.y1, U.y0 + 14);
        pU.setAttribute("d", caminho(grade.map(su), S.vari.map(sv)));
        linU.setAttribute("x1", su(S.b)); linU.setAttribute("x2", su(S.b));
        tU.setAttribute("x", Math.min(U.x1 - 40, Math.max(U.x0 + 60, su(S.b))));
        tU.textContent = `mínimo: β = ${num(S.b, 2)} (MQO)`;
        st.sv = sv;
      }
    }
    function desenhar(beta) {
      st.beta = beta;
      const S = SER[st.modo], y = S.y, bx = X.map((v) => v * beta);
      pBX.setAttribute("d", caminho(bx.map((_, i) => sx(i)), bx.map(sy)));
      // rótulos no fim das linhas, sem se sobrepor
      const rot = [[tY, sy(y[n - 1])], [tX, sy(X[n - 1])], [tBX, sy(bx[n - 1])]].sort((a, b) => a[1] - b[1]);
      rot.forEach((r, i) => { if (i) r[1] = Math.max(r[1], rot[i - 1][1] + 22); r[0].setAttribute("x", x1 + 8); r[0].setAttribute("y", r[1] + 6); });
      gSeg.innerHTML = "";
      for (let i = 4; i < n; i += 9) el("line", { x1: sx(i), x2: sx(i), y1: sy(y[i]), y2: sy(bx[i]), class: "giz-gap" }, gSeg);
      tBeta.textContent = `β = ${num(beta, 2)}`;
      const r = resto(y, beta), s = sr(S.S);
      pR.setAttribute("d", caminho(r.map((_, i) => sx(i)), r.map(s)));
      const t = df(r);
      tDF.textContent = `Dickey-Fuller: ${num(t, 1)} (crítico de Engle-Granger: −3,34)`;
      tDF.setAttribute("class", `gt ${t < -3.34 ? "gt-ok" : "gt-res"}`);
      if (svgU) {
        const i = Math.round(((beta - BMIN) / (BMAX - BMIN)) * 60);
        dotU.setAttribute("cx", su(beta));
        dotU.setAttribute("cy", st.sv(S.vari[Math.max(0, Math.min(60, i))]));
      }
      if (slider) slider.v = beta;
    }
    let tl = null;
    function girar() {
      if (tl) tl.kill();
      const p = { b: st.beta }, alvo = SER[st.modo].b, on = () => desenhar(p.b);
      tl = gsap.timeline()
        .to(p, { b: 0.6, duration: 0.9, ease: "power1.inOut", onUpdate: on })
        .to(p, { b: 2.5, duration: 1.8, ease: "power1.inOut", onUpdate: on })
        .to(p, { b: alvo, duration: 1.3, ease: "power3.out", onUpdate: on });
    }
    const modo = modos("bt-modos", () => { st.modo = modo.v; desenharModo(); girar(); });
    const bg = $("#bt-girar");
    if (bg) bg.addEventListener("click", () => { bg.blur(); girar(); });

    desenharModo(); desenhar(1);
    cena(caixa, (k, anim) => {
      const m = k >= 3 ? "indep" : "coint";
      if (m !== st.modo || !anim) { st.modo = m; if (modo) modo.escolher(m); desenharModo(); }
      vis(gBX, k >= 1, anim); vis(gR, k >= 2, anim);
      if (caixaU) vis(caixaU, k >= 2, anim);
      if (tl) tl.kill();
      if (anim && k === 0) { tracar(pY, 1.4); tracar(pX, 1.4); }
      if (anim && (k === 1 || k === 3)) girar();
      else desenhar(k >= 1 ? SER[st.modo].b : 1);
    });
  }

  function montarEG() {
    const caixa = $("#g-eg");
    if (!caixa) return;
    const P = D.pares.VALE3_BRAP4, n = P.z_f.length;
    const W = 760, H = 500, x0 = 60, x1 = 740;
    const svg = novoSvg(caixa, W, H);
    const sx = escala(0, n - 1, x0, x1);
    const tudo = P.pa_f.concat(P.pb_f), lo = Math.min(...tudo), hi = Math.max(...tudo);
    const sy = escala(lo, hi, 220, 30);
    const gP = el("g", {}, svg);
    eixoY(gP, sy, lo, hi, x0, x1, 3, 0, "%");
    el("path", { d: caminho(P.pa_f.map((_, i) => sx(i)), P.pa_f.map(sy)), class: "linha-a" }, gP);
    el("path", { d: caminho(P.pb_f.map((_, i) => sx(i)), P.pb_f.map(sy)), class: "linha-b" }, gP);
    texto(gP, x0, 18, `${P.a} (azul) e ${P.b} (laranja), variação acumulada na formação`, { class: "anot pequena fraco" });
    const gZ = el("g", {}, svg);
    const zl = Math.max(3, ...P.z_f.map(Math.abs)), sz = escala(-zl, zl, 465, 282);
    texto(gZ, x0, 266, `spread padronizado: log ${P.a} − ${num(P.theta, 2)} × log ${P.b}`, { class: "anot pequena c-roxo" });
    const gB = el("g", {}, gZ);
    el("rect", { x: x0, width: x1 - x0, y: sz(2), height: sz(-2) - sz(2), class: "banda" }, gB);
    el("line", { x1: x0, x2: x1, y1: sz(0), y2: sz(0), class: "linha-ref" }, gB);
    texto(gB, x1, sz(2) - 4, "+2 dp", { class: "anot pequena", "text-anchor": "end" });
    texto(gB, x1, sz(-2) + 16, "−2 dp", { class: "anot pequena", "text-anchor": "end" });
    const pz = el("path", { d: caminho(P.z_f.map((_, i) => sx(i)), P.z_f.map(sz)), class: "linha-spread" }, gZ);
    eixoDatas(svg, P.datas_f, sx, 492, 1);
    cena(caixa, (k, anim) => {
      vis(gZ, k >= 1, anim); vis(gB, k >= 2, anim);
      if (anim && k === 1) tracar(pz, 1.6);
    });
  }

  function montarRegras() {
    const caixa = $("#g-regras");
    if (!caixa) return;
    const J = D.janelas, W = 760, H = 460, x0 = 60, x1 = 740;
    const svg = novoSvg(caixa, W, H);
    // trajetória ilustrativa: pontos de controle interpolados com ruído de semente fixa
    const ctrl = [[0, 0.2], [25, 1.2], [40, 2.5], [58, 1.0], [70, 0.2], [85, -1.2], [100, -2.4], [112, -3.0], [122, -3.9], [135, -2.6], [150, -1.6], [165, -0.3]];
    const g = gerador(3), z = [];
    for (let t = 0; t <= 165; t++) {
      const j = ctrl.findIndex((c) => c[0] >= t), [ta, za] = ctrl[Math.max(0, j - 1)], [tb, zb] = ctrl[j];
      const base = tb === ta ? zb : za + ((t - ta) / (tb - ta)) * (zb - za);
      z.push(base + 0.18 * g.normal());
    }
    const pos = [];
    let p = 0, bloq = false;
    z.forEach((v) => {
      if (bloq && Math.abs(v) < J.entrada) bloq = false;
      if (p === 0 && !bloq) { if (v > J.entrada) p = -1; else if (v < -J.entrada) p = 1; }
      else if (p !== 0) { if (Math.abs(v) < J.saida) p = 0; else if (Math.abs(v) > J.stop) { p = 0; bloq = true; } }
      pos.push(p);
    });
    const sx = escala(0, z.length - 1, x0, x1), sz = escala(-4.5, 4.5, 440, 30);
    texto(svg, x0, 18, "z-score do spread (trajetória ilustrativa)", { class: "anot pequena fraco" });
    const gPos = el("g", {}, svg);
    let ini = null;
    pos.concat([0]).forEach((q, i) => {
      if (q !== 0 && ini === null) ini = i;
      if ((q === 0 || (ini !== null && q !== pos[ini])) && ini !== null) {
        const tipo = pos[ini];
        el("rect", { x: sx(ini), width: sx(i) - sx(ini), y: 30, height: 410, class: tipo > 0 ? "pos-long" : "pos-short" }, gPos);
        texto(gPos, (sx(ini) + sx(i)) / 2, 46, tipo > 0 ? "compra o spread" : "vende o spread", { class: "anot pequena", "text-anchor": "middle" });
        ini = q !== 0 ? i : null;
      }
    });
    el("line", { x1: x0, x2: x1, y1: sz(0), y2: sz(0), class: "linha-ref" }, svg);
    const lin = (v, cls, rot) => {
      const gg = el("g", {}, svg);
      [v, -v].forEach((w) => {
        el("line", { x1: x0, x2: x1, y1: sz(w), y2: sz(w), class: cls }, gg);
        texto(gg, x0 - 6, sz(w) + 5, (w > 0 ? "+" : "−") + num(Math.abs(w), 1), { class: "rotulo-eixo", "text-anchor": "end" });
      });
      texto(gg, x1, sz(v) - 5, rot, { class: "anot pequena", "text-anchor": "end" });
      return gg;
    };
    const gE = lin(J.entrada, "linha-banda", "entrada"), gS = lin(J.saida, "linha-saida", "saída"), gStop = lin(J.stop, "linha-stop", "stop");
    el("path", { d: caminho(z.map((_, i) => sx(i)), z.map(sz)), class: "linha-spread" }, svg);
    cena(caixa, (k, anim) => {
      vis(gE, k >= 1, anim); vis(gS, k >= 2, anim); vis(gStop, k >= 3, anim); vis(gPos, k >= 4, anim);
    });
  }

  function montarOOS(id = "#g-oos", chave = "VALE3_BRAP4") {
    const caixa = $(id);
    if (!caixa || !D.pares[chave]) return;
    const P = D.pares[chave], J = D.janelas, n = P.z_t.length;
    const W = 760, H = 520, x0 = 60, x1 = 740;
    const svg = novoSvg(caixa, W, H);
    const sx = escala(0, n - 1, x0, x1);
    const zl = Math.max(4, ...P.z_t) + 0.5, zb = Math.min(-4, ...P.z_t) - 0.3, sz = escala(zb, zl, 310, 30);
    texto(svg, x0, 18, `z-score do spread fora da amostra (${P.datas_t[0].slice(8, 10)}/${P.datas_t[0].slice(5, 7)}/${P.datas_t[0].slice(0, 4)} em diante)`, { class: "anot pequena fraco" });
    const gPos = el("g", {}, svg);
    let ini = null;
    P.pos.concat([0]).forEach((q, i) => {
      if (q !== 0 && ini === null) ini = i;
      if (ini !== null && (q === 0 || q !== P.pos[ini])) {
        el("rect", { x: sx(ini), width: Math.max(2, sx(i) - sx(ini)), y: 30, height: 280, class: P.pos[ini] > 0 ? "pos-long" : "pos-short" }, gPos);
        ini = q !== 0 ? i : null;
      }
    });
    const gB = el("g", {}, svg);
    [[J.entrada, "linha-banda"], [-J.entrada, "linha-banda"], [J.stop, "linha-stop"], [-J.stop, "linha-stop"]].forEach(([v, c]) =>
      el("line", { x1: x0, x2: x1, y1: sz(v), y2: sz(v), class: c }, gB));
    el("line", { x1: x0, x2: x1, y1: sz(0), y2: sz(0), class: "linha-ref" }, gB);
    eixoY(gB, sz, zb, zl, x0, x0, 4, 0);
    const pz = el("path", { d: caminho(P.z_t.map((_, i) => sx(i)), P.z_t.map(sz)), class: "linha-spread" }, svg);
    const iz = P.i_zmax;
    const gMax = el("g", {}, svg);
    el("circle", { cx: sx(iz), cy: sz(P.z_t[iz]), r: 8, class: "ponto-marca" }, gMax);
    texto(gMax, sx(iz) - 12, sz(P.z_t[iz]) + 4, `z = ${num(P.z_t[iz], 1)} em ${P.data_zmax}`, { class: "anot c-marca", "text-anchor": "end" });
    const gR = el("g", {}, svg);
    const lo = Math.min(0, ...P.pnl) - 1, hi = Math.max(0, ...P.pnl) + 1, sp = escala(lo, hi, 485, 360);
    texto(gR, x0, 348, "resultado acumulado da estratégia (% do capital em cada perna)", { class: "anot pequena fraco" });
    el("line", { x1: x0, x2: x1, y1: sp(0), y2: sp(0), class: "linha-ref" }, gR);
    el("path", { d: caminho(P.pnl.map((_, i) => sx(i)), P.pnl.map(sp)), class: P.ret_total >= 0 ? "linha-turq" : "linha-marca" }, gR);
    texto(gR, x1, sp(P.pnl[n - 1]) - 8, `${num(P.ret_total, 1)}%`, { class: "anot forte", "text-anchor": "end" });
    eixoDatas(svg, P.datas_t, sx, 512, 1);
    cena(caixa, (k, anim) => {
      vis(gPos, k >= 1, anim); vis(gMax, k >= 2, anim); vis(gR, k >= 3, anim);
      if (anim && k === 0) tracar(pz, 1.6);
    });
  }

  function montarVarredura() {
    const caixa = $("#g-varredura");
    if (!caixa) return;
    const V = D.varredura, n = V.n, cols = 31, lin = Math.ceil(n / cols);
    const W = 800, H = 470, lado = 21, gap = 4, x0 = 15, y0 = 60;
    const svg = novoSvg(caixa, W, H);
    const cels = V.p_form.map((_, i) => el("rect", { x: x0 + (i % cols) * (lado + gap), y: y0 + Math.floor(i / cols) * (lado + gap),
                                                    width: lado, height: lado, rx: 3, class: "celula" }, svg));
    const t1 = texto(svg, x0, 30, `${n} pares de ${V.n_ativos} ações da B3`, { class: "anot" });
    const t2 = texto(svg, x0, 30, `${V.n_sig} pares "cointegrados" na formação (valor-p < 5%)`, { class: "anot c-marca forte" });
    const t3 = texto(svg, x0 + 470, 30, `por acaso: ${num(V.n_esperado, 0)}`, { class: "anot" });
    const t4 = texto(svg, x0, 30, `fora da amostra, continuam cointegrados: ${V.n_sobrevive} de ${V.n_sig}`, { class: "anot forte c-marca" });
    const sig = V.p_form.map((p) => p < 0.05), sobra = V.p_form.map((p, i) => p < 0.05 && V.p_teste[i] < 0.05);
    cena(caixa, (k, anim) => {
      cels.forEach((c, i) => {
        c.setAttribute("class", "celula" + (k >= 1 && sig[i] ? (k >= 3 && sobra[i] ? " sobra" : " sig") : ""));
        gsap.to(c, { opacity: k >= 3 && !sobra[i] ? (sig[i] ? 0.35 : 0.25) : 1, duration: anim ? 0.4 : 0 });
      });
      vis(t1, k === 0, anim); vis(t2, k === 1 || k === 2, anim); vis(t3, k === 2, anim); vis(t4, k >= 3, anim);
    });
    const lt = $("#varredura-top");
    if (lt) lt.innerHTML = V.top.map((t, i) => `<li>${t} <span class="miudo">(valor-p ${num(V.top_p[i], 3)})</span></li>`).join("");
  }

  /* ====================================================================== */
  /* 4. Overfitting de backtest                                              */
  /* ====================================================================== */

  function montarOverfit() {
    const caixa = $("#g-overfit");
    if (!caixa) return;
    const O = D.overfit, W = 760, H = 500, x0 = 80, x1 = 740, y0 = 30, y1 = 440;
    const svg = novoSvg(caixa, W, H);
    const tudo = O.sharpe_is.concat(O.sharpe_oos), lo = Math.min(...tudo) - 0.1, hi = Math.max(...tudo) + 0.1;
    const sx = escala(lo, hi, x0, x1), sy = escala(lo, hi, y1, y0);
    eixoY(svg, sy, lo, hi, x0, x1, 5, 1);
    marcas(lo, hi, 5).forEach((v) => texto(svg, sx(v), y1 + 22, num(v, 1), { class: "rotulo-eixo", "text-anchor": "middle" }));
    texto(svg, (x0 + x1) / 2, y1 + 48, `Sharpe dentro da amostra (${O.is_[0].slice(0, 4)} a ${O.is_[1].slice(0, 4)})`, { class: "titulo-eixo", "text-anchor": "middle" });
    texto(svg, 18, (y0 + y1) / 2, "Sharpe fora da amostra", { class: "titulo-eixo", "text-anchor": "middle", transform: `rotate(-90 18 ${(y0 + y1) / 2})` });
    const diag = el("line", { x1: sx(lo), y1: sy(lo), x2: sx(hi), y2: sy(hi), class: "linha-ref" }, svg);
    const tDiag = texto(svg, sx(hi) - 4, sy(hi) + 18, "fora = dentro", { class: "anot pequena fraco", "text-anchor": "end" });
    const pts = O.sharpe_is.map((v, i) => el("circle", { cx: sx(v), cy: sy(O.sharpe_oos[i]), r: 4, class: "ponto-a" }, svg));
    const M = O.melhor;
    const gM = el("g", {}, svg);
    el("circle", { cx: sx(M.sis), cy: sy(M.soos), r: 9, class: "ponto-marca" }, gM);
    texto(gM, sx(M.sis) - 14, sy(M.soos) - 14, `médias de ${M.curta} e ${M.longa} dias`, { class: "anot c-marca", "text-anchor": "end" });
    const gIs = el("g", {}, svg);
    el("line", { x1: sx(M.sis), x2: sx(M.sis), y1: y1, y2: sy(M.soos), class: "linha-banda" }, gIs);
    texto(gIs, sx(M.sis) - 6, y1 - 8, `dentro: ${num(M.sis, 2)}`, { class: "anot c-marca", "text-anchor": "end" });
    const gOos = el("g", {}, svg);
    el("line", { x1: x0, x2: sx(M.sis), y1: sy(M.soos), y2: sy(M.soos), class: "linha-banda" }, gOos);
    texto(gOos, x0 + 6, sy(M.soos) + 18, `fora: ${num(M.soos, 2)}`, { class: "anot c-marca" });
    el("line", { x1: x0, x2: x1, y1: sy(O.ibov_oos), y2: sy(O.ibov_oos), class: "linha-saida" }, gOos);
    texto(gOos, x1, sy(O.ibov_oos) - 6, `só comprar o Ibovespa: ${num(O.ibov_oos, 2)}`, { class: "anot c-turquesa", "text-anchor": "end" });
    cena(caixa, (k, anim) => {
      pts.forEach((p) => p.setAttribute("class", k >= 1 ? "ponto-fraco" : "ponto-a"));
      vis(gM, k >= 1, anim); vis(gIs, k >= 1, anim); vis(gOos, k >= 2, anim);
      vis(diag, k >= 3, anim); vis(tDiag, k >= 3, anim);
    });
  }

  /* ---------- cronômetros dos quizzes (mesmos do Lab 2) ------------------- */

  function montarCronometros() {
    document.querySelectorAll(".cronometro").forEach((c) => {
      const total = +(c.dataset.segundos || 40);
      const R = 86, L = 2 * Math.PI * R;
      const svg = el("svg", { viewBox: "0 0 210 210" }, c);
      el("circle", { cx: 105, cy: 105, r: R, class: "anel-fundo" }, svg);
      const anel = el("circle", { cx: 105, cy: 105, r: R, class: "anel", transform: "rotate(-90 105 105)",
                                  "stroke-dasharray": L, "stroke-dashoffset": 0 }, svg);
      const nume = texto(svg, 105, 128, String(total), { class: "num", "text-anchor": "middle" });
      const instr = document.createElement("div");
      instr.className = "instr";
      c.appendChild(instr);
      const fmt = c.dataset.formato ? `<br>formato: <b>${c.dataset.formato}</b>` : "";
      const INI = `clique para começar · digitem no chat e <b>só enviem no zero</b>${fmt}`;
      let tw = null;
      function zerar() {
        if (tw) tw.kill();
        tw = null;
        anel.classList.remove("fim");
        gsap.set(anel, { attr: { "stroke-dashoffset": 0 } });
        gsap.set(svg, { scale: 1 });
        nume.textContent = String(total);
        instr.innerHTML = INI;
      }
      c.addEventListener("click", () => {
        if (tw) { zerar(); return; }
        const p = { s: total };
        instr.innerHTML = `pensem e digitem, mas <b>não enviem ainda</b>${fmt}`;
        tw = gsap.to(p, {
          s: 0, duration: total, ease: "none",
          onUpdate: () => {
            nume.textContent = String(Math.ceil(p.s));
            anel.setAttribute("stroke-dashoffset", String(L * (1 - p.s / total)));
          },
          onComplete: () => {
            anel.classList.add("fim");
            nume.textContent = "0";
            instr.innerHTML = "<b>Enviem agora!</b> (clique para reiniciar)";
            gsap.fromTo(svg, { scale: 1.12, transformOrigin: "50% 50%" }, { scale: 1, duration: 0.8, ease: "elastic.out(1, 0.35)" });
          },
        });
      });
      zerar();
      const s = c.closest("section");
      const sairAnt = s._sair;
      s._sair = () => { if (sairAnt) sairAnt(); zerar(); };
    });
  }

  /* ---------- ligação com o revealjs ------------------------------------ */

  function atualizar(slide, anim) {
    if (!slide) return;
    const k = [...slide.querySelectorAll(".fragment.passo")].filter((f) => f.classList.contains("visible")).length;
    if (slide._cena) slide._cena(k, anim);
    for (const caixa of slide.querySelectorAll(".legendas")) {
      const filhos = [...caixa.children];
      const alvo = Math.min(k, filhos.length - 1);
      filhos.forEach((n, i) => {
        gsap.to(n, i === alvo ? { autoAlpha: 1, y: 0, duration: anim ? 0.3 : 0, delay: anim ? 0.1 : 0, overwrite: true }
                              : { autoAlpha: 0, duration: anim ? 0.15 : 0, overwrite: true });
      });
    }
  }

  /* equação do VAR: do AR(1) do IPCA até o sistema estimado, termo a termo */
  function montarEqVar() {
    const caixa = $("#eq-var");
    if (!caixa) return;
    const q = (s) => [...caixa.querySelectorAll(s)];
    const cruz = q(".t-cruz"), lag = q(".t-lag"), outras = q(".eq-outra"), mat = q(".eq-matriz"), est = q(".eq-estimada");
    // termos dentro da linha somem de verdade (display: none), para o ε não ficar solto no fim
    const mostra = (ns, on, anim, extra = {}) => ns.forEach((n) => {
      const emLinha = n.classList.contains("t");
      if (on && emLinha) n.style.display = "inline-block";
      gsap.to(n, { autoAlpha: on ? 1 : 0, y: on ? 0 : 8, duration: anim ? 0.45 : 0, overwrite: true, ...extra,
                   onComplete: () => { if (!on && emLinha) n.style.display = "none"; } });
    });
    cena(caixa, (k, anim) => {
      mostra(cruz, k >= 1, anim);
      cruz.forEach((n) => n.classList.toggle("realce", k === 1));
      mostra(lag, k >= 2, anim); mostra(outras, k >= 2, anim, { stagger: anim ? 0.2 : 0 });
      mostra(mat, k >= 3, anim); mostra(est, k >= 4, anim);
      if (anim && k === 1) gsap.fromTo(cruz, { scale: 1.15 }, { scale: 1, duration: 0.5, ease: "back.out(2)" });
    });
  }

  /* código do VAR: cada passo acende um bloco e mostra a saída */
  function montarCodVar() {
    const caixa = $("#cod-var");
    if (!caixa) return;
    const linhas = [...caixa.querySelectorAll(".lc")], saidas = [...caixa.querySelectorAll(".saida")];
    cena(caixa, (k, anim) => {
      linhas.forEach((l) => {
        const g = +l.dataset.g;
        gsap.to(l, { autoAlpha: g > k ? 0 : g === k ? 1 : 0.4, x: g > k ? -12 : 0, duration: anim ? 0.35 : 0, overwrite: true });
        l.classList.toggle("ativa", g === k);
      });
      saidas.forEach((s) => gsap.to(s, { autoAlpha: +s.dataset.g <= k ? 1 : 0, duration: anim ? 0.4 : 0,
                                          delay: anim && +s.dataset.g === k ? 0.6 : 0, overwrite: true }));
    });
  }

  const montarOOS2 = () => montarOOS("#g-oos2", "SANB11_BBDC4");

  /* botão de copiar o prompt sugerido */
  function montarPrompt() {
    const b = $("#prompt-ia .copiar"), pre = $("#prompt-ia pre");
    if (!b || !pre) return;
    b.addEventListener("click", (ev) => {
      ev.stopPropagation();
      navigator.clipboard.writeText(pre.innerText).then(() => { b.textContent = "copiado"; setTimeout(() => { b.textContent = "copiar"; }, 1500); });
    });
  }

  function iniciar() {
    for (const f of [montarNumeros, montarEspuria, montarPetr, montarMacro, montarEqVar, montarCodVar, montarVarDiag, montarGranger,
                     montarIrf, montarSimVar, montarCoint, montarBeta, montarEG, montarRegras, () => montarOOS(), montarOOS2,
                     montarVarredura, montarOverfit, montarPrompt, montarCronometros]) {
      try { f(); } catch (e) { console.error("[lab06]", f.name, e); }
    }
    for (const s of document.querySelectorAll(".reveal .slides > section")) atualizar(s, false);
    const R = window.Reveal;
    R.on("fragmentshown", () => atualizar(R.getCurrentSlide(), true));
    R.on("fragmenthidden", () => atualizar(R.getCurrentSlide(), true));
    R.on("slidechanged", (e) => {
      if (e.previousSlide && e.previousSlide._sair) e.previousSlide._sair();
      atualizar(e.currentSlide, false);
    });
    atualizar(R.getCurrentSlide(), false);
  }

  function quandoPronto() {
    const R = window.Reveal;
    if (!R || !window.gsap) return setTimeout(quandoPronto, 50);
    if (R.isReady && R.isReady()) iniciar();
    else R.on("ready", iniciar);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", quandoPronto);
  else quandoPronto();
})();
