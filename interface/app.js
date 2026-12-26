"use strict";
const $ = (id) => document.getElementById(id), $$ = (s) => [...document.querySelectorAll(s)];
const br = (v, c = 2) => v == null ? "–" : Number(v).toLocaleString("pt-BR", { minimumFractionDigits: c, maximumFractionDigits: c });
const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const PLX = document.body.dataset.programa === "plaxis";
const COLS = ["nome", "espessura", "gamma", "gamma_sat", "phi", "c", "delta", "E", "nu", ...(PLX ? ["Rinter"] : [])];
let cat = null, caso = null, exemplos = [], pedido = 0, relogio = null;

async function api(url, corpo) {
  const r = await fetch(url, corpo === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) });
  const d = await r.json();
  if (!r.ok || d.erro && url !== "/api/estado") throw new Error(d.erro || r.statusText);
  return d;
}
const achar = (l, id) => l.find((f) => String(f.id) === String(id));
const valor = (el) => el.type === "number" ? (el.value === "" ? null : Number(el.value)) : el.value;

// ---------------------------------------------------------------- figuras
function icone(pts, terreno) {
  let p, x0, x1, z0, z1;
  if (terreno) { x0 = -1; x1 = 4.4; z0 = -1.9; z1 = 2; } else {
    if (!pts.length) return '<svg viewBox="0 0 54 48"><text x="27" y="33" text-anchor="middle" font-size="26" fill="#333">?</text></svg>';
    const X = pts.map((q) => q[0]), Z = pts.map((q) => q[1]); x0 = Math.min(...X); x1 = Math.max(...X); z0 = Math.min(...Z); z1 = Math.max(...Z);
  }
  const k = Math.min(46 / (x1 - x0), 42 / (z1 - z0));
  const S = ([x, z]) => `${(27 + (x - (x0 + x1) / 2) * k).toFixed(1)},${(24 + (z - (z0 + z1) / 2) * k).toFixed(1)}`;
  if (!terreno) return `<svg viewBox="0 0 54 48"><polygon points="${pts.map(S).join(" ")}" fill="#bfc3c9" stroke="#222"/></svg>`;
  const a = pts[pts.length - 2], b = pts[pts.length - 1];
  p = [...pts.slice(0, -1), [x1, a[1] + (x1 - a[0]) * (b[1] - a[1]) / (b[0] - a[0])]];
  const muro = [[-0.35, 0], [0, 0], [0, 1.9], [-0.7, 1.9]];
  let deg = "";
  p.forEach((q, i) => { if (i && Math.abs(q[0] - p[i - 1][0]) < 1e-9) deg += `<polyline points="${S(p[i - 1])} ${S(q)}" stroke="#0d1b7a" stroke-width="2.5"/>`; });
  return `<svg viewBox="0 0 54 48"><polygon points="${[...p, [x1, 1.9], [0, 1.9]].map(S).join(" ")}" fill="#fbe27a"/><polyline points="${p.map(S).join(" ")}" fill="none" stroke="#e53935" stroke-width="1.8"/>${deg}<polygon points="${muro.map(S).join(" ")}" fill="#bfc3c9" stroke="#222"/></svg>`;
}
function figuras(div, lista, terreno, escolher) {
  div.innerHTML = "";
  for (const f of lista) {
    const b = document.createElement("button"); b.type = "button"; b.title = f.nome; b.setAttribute("aria-label", f.nome); b.dataset.id = f.id;
    b.innerHTML = icone(f.pts, terreno && f.id !== "geral" || terreno); b.onclick = () => escolher(f.id); div.append(b);
  }
}
function campo(alvo, c, chave) {
  const l = document.createElement("label");
  l.innerHTML = `${esc(c.id)}${c.id[0] === "s" ? "" : " (m)"}: ${esc(c.rotulo)}<input type="number" step="any" data-${chave}="${c.id}">`;
  l.querySelector("input").value = alvo[c.id] ?? ""; return l;
}
function escolherForma(id) {
  const f = achar(cat.formas, id), g = caso.geometria;
  g.forma = f.id;
  f.campos.forEach((c) => { if (g[c.id] == null) g[c.id] = c.padrao; });
  if (f.id === "geral" && !g.pontos) g.pontos = "0 0; 0 3; 0.5 3; 0.5 3.6; -1.8 3.6; -1.8 3; -1.2 3; -0.6 0";
  mostrarForma(); mudou();
}
function mostrarForma() {
  const f = achar(cat.formas, caso.geometria.forma);
  $$("#formas button").forEach((b) => b.classList.toggle("ativa", b.dataset.id === String(f.id)));
  $("forma-nome").textContent = f.id === "geral" ? f.nome : `Forma ${f.id + 1}: ${f.nome}`;
  $("campos-forma").replaceChildren(...f.campos.map((c) => campo(caso.geometria, c, "g")));
  $("pontos-forma").hidden = f.id !== "geral";
  document.querySelector("textarea[data-g]").value = textoPontos(caso.geometria.pontos);
  const o = caso.otimizador || {};
  document.querySelector("#faixas tbody").innerHTML = f.campos.map((c) => `<tr><td>${c.id}: ${esc(c.rotulo)}</td><td>${br(caso.geometria[c.id])}</td>` +
    ["min", "max", "passo"].map((k) => `<td><input type="number" step="any" aria-label="${c.id} ${k}" data-o="${c.id}_${k}" value="${o[c.id + "_" + k] ?? ""}"></td>`).join("") + "</tr>").join("");
}
const PADRAO_T = { s: 3, d: 3, x1: 1, x2: 2, x3: 1, x4: 2, z1: 1, z2: 1 };
function escolherTerreno(id) {
  const f = achar(cat.terrenos, id), t = caso.terreno;
  t.forma = f.id; f.campos.forEach((c) => { if (t[c.id] == null) t[c.id] = PADRAO_T[c.id]; });
  if (f.id === "geral" && !t.pontos) t.pontos = "0 0; 1 0; 3 -1.5; 5 -1.5";
  mostrarTerreno(); mudou();
}
function mostrarTerreno() {
  const f = achar(cat.terrenos, caso.terreno.forma);
  $$("#terrenos button").forEach((b) => b.classList.toggle("ativa", b.dataset.id === String(f.id)));
  $("terreno-nome").textContent = f.nome;
  $("campos-terreno").replaceChildren(...f.campos.map((c) => campo(caso.terreno, c, "t")));
  $("pontos-terreno").hidden = f.id !== "geral";
  document.querySelector("textarea[data-t]").value = textoPontos(caso.terreno.pontos);
}
const textoPontos = (p) => Array.isArray(p) ? p.map((q) => q.join(" ")).join("; ") : (p || "");

// ---------------------------------------------------------------- formulário
function linhaCamada(cm) {
  const tr = document.createElement("tr");
  tr.innerHTML = COLS.map((k) => `<td><input ${k === "nome" ? 'type="text"' : 'type="number" step="any"'} aria-label="${k}" data-k="${k}" value="${esc(cm[k] ?? "")}"></td>`).join("") + '<td><button type="button" aria-label="tirar camada">×</button></td>';
  tr.querySelector("button").onclick = () => { if (tr.parentNode.rows.length > 1) { tr.remove(); lerCamadas(); mudou(); } };
  return tr;
}
function lerCamadas() {
  caso.camadas = [...document.querySelector("#camadas tbody").rows].map((tr) => Object.fromEntries([...tr.querySelectorAll("input")].map((i) => [i.dataset.k, valor(i)])));
  const s = document.querySelector('[data-f="solo"]'), at = caso.ff.solo;
  s.innerHTML = caso.camadas.map((c) => `<option>${esc(c.nome)}</option>`).join("");
  if (caso.camadas.some((c) => c.nome === at)) s.value = at; else caso.ff.solo = s.value;
}
function abrir(c) {
  caso = structuredClone(c);
  caso.geometria ??= {}; caso.geometria.forma ??= 9;
  caso.terreno ??= caso.s_terreno ? { forma: 1, s: caso.s_terreno } : { forma: 0 }; caso.terreno.h ??= 0;
  caso.ff = { tipo: "nao", h: 0, f: 0, ...(caso.ff || {}) }; caso.fundacao = { tipo: "profile", ...(caso.fundacao || {}) };
  caso.material = { tipo: "concreto", gama_c: 1.68, ...(caso.material || {}) }; caso.uplift ||= "not considered"; caso.R_modo ||= "calculada"; caso.tensao ||= "rectangle";
  for (const k of ["h1", "h2"]) if (caso[k] >= 1000) caso[k] = null;
  caso.camadas.forEach((cm, i) => { if (i === caso.camadas.length - 1) cm.espessura = null; });
  document.querySelector("#camadas tbody").replaceChildren(...caso.camadas.map(linhaCamada)); lerCamadas();
  $$("[data-c]").forEach((i) => { const v = caso[i.dataset.c]; i.value = Array.isArray(v) ? v.join(" ") : v ?? ""; });
  for (const [at, o] of [["m", caso.material], ["f", caso.ff], ["d", caso.fundacao]]) $$(`[data-${at}]`).forEach((i) => { i.value = o[i.dataset[at]] ?? ""; });
  document.querySelector('input[data-t="h"]').value = caso.terreno.h;
  if (PLX) mostrarPlaxis();
  mostrarForma(); mostrarTerreno(); condicoes(); mudou();
}
// campos da aba PLAXIS, montados com a lista do servidor (nome no PLAXIS e explicação)
function mostrarPlaxis() {
  const o = caso.plaxis ??= {}, div = $("campos-plaxis"); div.innerHTML = "";
  for (const g of new Set(cat.plaxis.map((c) => c.grupo))) {
    const h = document.createElement("h2"), d = document.createElement("div"); h.textContent = g; d.className = "campos";
    for (const c of cat.plaxis.filter((x) => x.grupo === g)) {
      if (o[c.id] === undefined) o[c.id] = c.padrao;
      const l = document.createElement("label"); l.append(c.rotulo + (c.un ? ` (${c.un})` : ""));
      const i = document.createElement(c.tipo === "opcao" ? "select" : "input");
      if (c.tipo === "opcao") i.innerHTML = c.opcoes.map(([v, r]) => `<option value="${esc(v)}">${esc(r)}</option>`).join(""); else { i.type = c.tipo === "txt" ? "text" : "number"; i.step = "any"; }
      i.dataset.p = c.id; i.value = o[c.id] ?? "";
      const s = document.createElement("span"); s.className = "dica"; s.textContent = c.dica; l.append(i, s);
      if (c.tipo === "txt") l.className = "largo";
      if (c.id.startsWith("hs_")) l.dataset.hs = "";
      d.append(l);
    }
    div.append(h, d);
  }
}
function condicoes() {
  $$("[data-hs]").forEach((l) => { l.hidden = caso.plaxis.modelos === "MC"; });
  $$("[data-se]").forEach((l) => { l.hidden = l.dataset.se !== caso.material.tipo; });
  $$("[data-fd]").forEach((l) => { l.hidden = !l.dataset.fd.split(" ").includes(caso.fundacao.tipo); });
  $("campo-R").hidden = caso.R_modo !== "informada";
}
document.addEventListener("input", (e) => {
  const d = e.target.dataset; if (!caso || !d) return;
  const v = valor(e.target);
  if (d.c) caso[d.c] = v; else if (d.g) caso.geometria[d.g] = v; else if (d.t) caso.terreno[d.t] = v; else if (d.m) caso.material[d.m] = v;
  else if (d.f) caso.ff[d.f] = v; else if (d.d) caso.fundacao[d.d] = v; else if (d.k) lerCamadas(); else if (d.p) caso.plaxis[d.p] = v;
  else if (d.o) { (caso.otimizador ??= {})[d.o] = v; return; } else return;
  condicoes(); mudou();
});

// ---------------------------------------------------------------- desenho e cálculo ao vivo
function mudou() { clearTimeout(relogio); relogio = setTimeout(atualizar, 300); }
async function atualizar() {
  const n = ++pedido;
  try {
    const m = await api("/api/croqui", { caso });
    if (n !== pedido) return;
    $("erro").hidden = true; Vista3D.desenhar($("v3d"), m); secao(m);
    $("veredito").textContent = "calculando"; $("veredito").className = "dica";
    const r = await api("/api/calcular", { caso });
    if (n === pedido) mostrarResultado(r);
  } catch (e) {
    if (n !== pedido) return;
    $("erro").hidden = false; $("erro").textContent = e.message; $("resultado").innerHTML = ""; $("veredito").textContent = "";
  }
}
// Desenho da seção com as cotas editáveis, como no GEO5: verde = medida que se digita no desenho, preto = calculada.
let ultimo = null;
function secao(m) {
  ultimo = m;
  const div = $("secao"), W = Math.max(260, div.clientWidth), H = m.zr, C = [];
  const ult = m.terreno.at(-1), pen = m.terreno.at(-2), mostra = m.terreno.length > 2 ? ult[0] : 0;
  const x0 = m.xt - 0.35 * H, x1 = Math.max(m.xr + 0.55 * H, mostra + 0.15 * H), zb = Math.max(1.18 * H, m.zt * 1.18);
  const zf = pen[1] + (x1 - pen[0]) * (ult[1] - pen[1]) / (ult[0] - pen[0]);
  const tras = [...m.terreno.filter((p) => p[0] < x1), [x1, zf]], zt = Math.min(0, ...tras.map((p) => p[1]));
  const ESQ = 96, TOPO = 78, k = Math.min((W - ESQ - 8) / (x1 - x0), 330 / (zb - zt)), Hh = Math.round(TOPO + Math.max((zb - zt) * k + 8, (Math.max(m.zr, m.zt) - zt) * k + 58));
  const px = (x) => ESQ + (x - x0) * k, pz = (z) => TOPO + (z - zt) * k, S = ([x, z]) => `${px(x).toFixed(1)},${pz(z).toFixed(1)}`, P = (l) => l.map(S).join(" ");
  let xf = m.xt;                                             // face da frente na altura do solo
  m.face.some((p, i) => { const q = m.face[i + 1]; if (!q || q[1] <= p[1] || m.zf < p[1] - 1e-9 || m.zf > q[1] + 1e-9) return false; xf = p[0] + (m.zf - p[1]) * (q[0] - p[0]) / (q[1] - p[1]); return true; });
  const solo = [[x0, m.zf], [xf, m.zf], ...m.face.filter((p) => p[1] < m.zf - 1e-9).reverse(), [0, 0], ...tras, [x1, zb], [x0, zb]];
  let s = `<svg viewBox="0 0 ${W} ${Hh}" width="${W}" height="${Hh}" font-family="Segoe UI,Arial" font-size="11"><defs><clipPath id="cs"><polygon points="${P(solo)}"/></clipPath>` +
    '<marker id="mv" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1L7 4L0 7" fill="none" stroke="context-stroke"/></marker></defs><g clip-path="url(#cs)">';
  m.camadas.forEach((c, i) => {
    const t = i ? c.z_topo : zt - 1, b = Math.min(c.z_base, zb);
    if (t < zb) s += `<polygon points="${P([[x0, t], [x1, t], [x1, b], [x0, b]])}" fill="${Vista3D.SOLOS[i % 6]}" stroke="#a58a55" stroke-width=".6"/>`;
  });
  s += `</g><polyline points="${P(tras)}" fill="none" stroke="#5d4037" stroke-width="1.6"/><polygon points="${P(m.pts)}" fill="#c9ccd1" stroke="#6a1b7a" stroke-width="1.8"/>`;
  m.camadas.forEach((c, i) => { const t = Math.max(i ? c.z_topo : Math.max(0, zf), 0); if (t < zb - 0.05 * H) s += `<text x="${px(x1) - 4}" y="${pz(t) + 14}" text-anchor="end">${esc(c.nome)}</text>`; });
  const linha = (x, z, u, v, cor) => { s += `<line x1="${x}" y1="${z}" x2="${u}" y2="${v}" stroke="${cor}" marker-start="url(#mv)" marker-end="url(#mv)"/>`; };
  const guia = (x, z, u, v, cor) => { s += `<line x1="${x}" y1="${z}" x2="${u}" y2="${v}" stroke="${cor}" stroke-width=".6"/>`; };
  const V = "#1b7a3d", N = "#222", caixa = (id, x, z, antes = "", depois = "", v = null) => C.push({ id, x, z, antes, depois, v });
  // muro
  const xe = px(x0) - 34, xd = px(m.xr) + 26;
  for (const c of m.cotas_muro) {
    const id = "g." + c.campo, [ax, az, bx, bz] = [px(c.a[0]), pz(c.a[1]), px(c.b[0]), pz(c.b[1])];
    if (c.tipo === "h") { const z = az - 14; guia(ax, az, ax, z - 3, V); guia(bx, az, bx, z - 3, V); linha(ax, z, bx, z, V); caixa(id, (ax + bx) / 2, z - 12); }
    else if (c.tipo === "hb") { const z = az - (c.campo === "k4" ? -14 : 14); guia(ax, az, ax, z, V); guia(bx, az, bx, z, V); linha(ax, z, bx, z, V); caixa(id, (ax + bx) / 2, z + (c.campo === "k4" ? 12 : -12)); }
    else if (c.tipo === "v") { guia(ax, az, xe - 3, az, V); guia(bx, bz, xe - 3, bz, V); linha(xe, az, xe, bz, V); caixa(id, xe, (az + bz) / 2); }
    else if (c.tipo === "vd") { guia(ax, az, xd + 3, az, V); guia(bx, bz, xd + 3, bz, V); linha(xd, az, xd, bz, V); caixa(id, xd + 28, (az + bz) / 2); }
    else if (c.campo === "s2") caixa(id, (ax + bx) / 2, (az + bz) / 2 + 13, "1:"); else caixa(id, (ax + bx) / 2, (az + bz) / 2, "", ":1");
  }
  // totais (calculados)
  const zB = pz(Math.max(m.zr, m.zt)) + 36, xH = xe - 42;
  guia(px(m.xt), pz(m.zt), px(m.xt), zB + 3, N); guia(px(m.xr), pz(m.zr), px(m.xr), zB + 3, N); linha(px(m.xt), zB, px(m.xr), zB, N);
  s += `<text x="${(px(m.xt) + px(m.xr)) / 2}" y="${zB + 13}" text-anchor="middle">B = ${br(m.B)}</text>`;
  linha(xH, pz(0), xH, pz(Math.max(m.zr, m.zt)), N); s += `<text x="${xH - 4}" y="${pz(m.zr / 2)}" text-anchor="middle" transform="rotate(-90 ${xH - 4} ${pz(m.zr / 2)})">${br(Math.max(m.zr, m.zt))}</text>`;
  // terreno
  const zT = pz(zt) - 14;
  for (const c of m.cotas_terreno) {
    const id = "t." + c.campo, [ax, az, bx, bz] = [px(c.a[0]), pz(c.a[1]), px(Math.min(c.b[0], x1)), pz(c.tipo === "i" && c.b[0] > x1 ? c.a[1] + (c.b[1] - c.a[1]) * (x1 - c.a[0]) / (c.b[0] - c.a[0]) : c.b[1])];
    if (c.tipo === "th") { const z = zT - 26; guia(ax, az, ax, z - 3, V); guia(bx, bz, bx, z - 3, V); linha(ax, z, bx, z, V); caixa(id, (ax + bx) / 2, z - 12); }
    else if (c.tipo === "tv") { const x = Math.max(ax, bx) + 16; guia(ax, az, x, az, V); guia(bx, bz, x, bz, V); linha(x, az, x, bz, V); caixa(id, x + 26, (az + bz) / 2); }
    else caixa(id, (ax + bx) / 2, (az + bz) / 2 - 2, "1:");
  }
  if (caso.terreno.h > 0) { const x = px(m.terreno[0][0]) + 14; linha(x, pz(0), x, pz(m.terreno[0][1]), V); caixa("t.h", x + 28, pz(m.terreno[0][1] / 2)); }
  // água, sobrecarga e frente
  for (const [q, h, xa, xb] of [["c.h1", m.h1, 0, x1], ["c.h2", m.h2, x0, m.xt]]) if (h < zb) {
    s += `<polyline points="${P([[xa, h], [xb, h]])}" stroke="#1565c0" stroke-width="1.4" stroke-dasharray="7 4"/>`; caixa(q, q === "c.h1" ? px(x1) - 48 : px((xa + xb) / 2), pz(h) + 12, "NA ");
  }
  if (m.q > 0) {
    for (let i = 0; i < 12; i++) {
      const x = 0.05 + (x1 - 0.1) * i / 11, t = Math.max(0, Math.min(tras.findLastIndex((p) => p[0] <= x), tras.length - 2)), p = tras[t], q = tras[t + 1], z = p[1] + (x - p[0]) * (q[1] - p[1]) / (q[0] - p[0] || 1);
      const [X, Z] = [px(x), pz(z)]; s += `<path d="M${X} ${Z - 18}V${Z - 3}m-3 -5l3 5l3 -5" stroke="#c62828" fill="none"/>`;
    }
    caixa("c.q", px(x1) - 34, pz(zf) - 28, "q ");
  }
  if (m.ff_h > 0) { const x = px(x0) + 14; linha(x, pz(m.zf), x, pz(m.zt), V); caixa("f.h", x + 28, pz((m.zf + m.zt) / 2)); }
  m.pts.forEach((p) => { s += `<circle cx="${px(p[0])}" cy="${pz(p[1])}" r="2.4" fill="#6a1b7a"/>`; });
  // caixas: afasta as que se sobrepõem
  const LG = 54, AL = 20, postas = [];
  for (const c of C) {
    c.x = Math.max(LG / 2 + 2, Math.min(W - LG / 2 - 2, c.x)); c.w = LG + (c.antes.length > 2 ? 16 : 0);
    let melhor = null;
    for (const [dx, dz] of [[0, 0], [0, -AL], [0, AL], [LG, 0], [-LG, 0], [LG, -AL], [-LG, -AL], [LG, AL], [-LG, AL], [0, -2 * AL], [0, 2 * AL], [2 * LG, 0]]) {
      const x = c.x + dx, z = c.z + dz;
      if (x < LG / 2 || x > W - LG / 2 || z < 8 || z > Hh - 8) continue;
      if (!postas.some((q) => Math.abs(q.x - x) < (q.w + c.w) / 2 && Math.abs(q.z - z) < AL)) { melhor = [x, z]; break; }
    }
    if (melhor) [c.x, c.z] = melhor;
    postas.push(c);
  }
  const ed = document.activeElement, foco = ed?.dataset?.cota, texto = ed?.value, sel = foco && [ed.selectionStart, ed.selectionEnd];
  div.style.height = Hh + "px";
  div.innerHTML = s + "</svg>" + C.map((c) => {
    const [o, f] = c.id.split("."), v = (o === "c" ? caso : alvos()[o])[f];
    return `<label class="cota" style="left:${c.x}px;top:${c.z}px" title="${esc(nomeCota(c.id))}">${c.antes}<input inputmode="decimal" data-cota="${c.id}" aria-label="${esc(nomeCota(c.id))}" value="${br(v)}">${c.depois}</label>`;
  }).join("");
  if (foco) { const i = div.querySelector(`[data-cota="${foco}"]`); if (i) { i.focus(); i.value = texto; i.setSelectionRange(...sel); } }      // não perde o que está sendo digitado
}
const alvos = () => ({ g: caso.geometria, t: caso.terreno, f: caso.ff });
function nomeCota(id) {
  const [o, f] = id.split("."), l = o === "g" ? achar(cat.formas, caso.geometria.forma).campos : o === "t" ? achar(cat.terrenos, caso.terreno.forma).campos : [];
  return `${f}: ${achar(l, f)?.rotulo ?? { "c.h1": "nível d'água atrás", "c.h2": "nível d'água na frente", "c.q": "sobrecarga (kPa)", "f.h": "espessura de solo na frente", "t.h": "profundidade do terreno abaixo do topo do muro" }[id]}`;
}
$("secao").addEventListener("change", (e) => {
  const id = e.target.dataset.cota; if (!id) return;
  const v = Number(e.target.value.trim().replace(",", ".")), [o, f] = id.split(".");
  if (e.target.value.trim() === "" || !isFinite(v)) { secao(ultimo); return; }
  (o === "c" ? caso : alvos()[o])[f] = v;
  const campo = document.querySelector(`#entrada [data-${o}="${f}"]`); if (campo) campo.value = v;      // mesmo valor no formulário
  mudou();
});
$("secao").addEventListener("keydown", (e) => { if (e.key === "Enter") e.target.dispatchEvent(new Event("change", { bubbles: true })); });
$("secao").addEventListener("focusin", (e) => { if (e.target.select) e.target.select(); });
let larg = 0;                                                 // redesenha quando a largura do quadro muda (janela, barra de rolagem)
new ResizeObserver(() => { const w = $("secao").clientWidth; if (w !== larg) { larg = w; if (ultimo) secao(ultimo); } }).observe($("secao"));
const situacao = (b) => `<span class="${b ? "ok" : "nok"}">${b ? "atende" : "não atende"}</span>`;
function mostrarResultado(r) {
  $("veredito").textContent = r.ok ? "atende a tudo" : "não atende"; $("veredito").className = r.ok ? "ok" : "nok";
  const v = r.verificacoes, L = [];
  const lin = (n, a, b, ok, c = 2, sinal = "≥") => L.push(`<tr><td>${n}</td><td>${a == null ? "sem ação" : br(a, c)}</td><td>${sinal} ${br(b, c)}</td><td>${situacao(ok)}</td></tr>`);
  if (r.instavel) L.push(`<tr><td>Tombamento</td><td>${br(r.FS_o)}</td><td>≥ ${br(r.exigido.FS_o)}</td><td>${situacao(false)}</td></tr>`);
  else {
    lin("Tombamento", r.FS_o, r.exigido.FS_o, v.tombamento); lin("Deslizamento", r.FS_s, r.exigido.FS_s, v.deslizamento);
    lin("Excentricidade e/B", r.e_rel, r.exigido.e_adm, v.excentricidade, 3, "≤"); lin("Capacidade de carga", r.FS_b, r.exigido.FS_b, v.capacidade);
    L.push(`<tr><td>Tensões nas seções do muro</td><td>${r.secoes.filter((s) => s.ok).length} de ${r.secoes.length}</td><td>todas</td><td>${situacao(v.secoes)}</td></tr>`);
  }
  if (r.global) lin("Estabilidade global (Bishop)", r.global.FS, r.exigido.FS_g, r.global.ok); else L.push('<tr><td>Estabilidade global</td><td colspan="3">sem círculo válido na busca</td></tr>');
  let h = `<table><tr><th>Verificação</th><th>calculado</th><th>exigido</th><th></th></tr>${L.join("")}</table>`;
  if (!r.instavel) h += `<p class="dica">Tensão na base ${br(r.sigma)} kPa · capacidade de carga ${br(r.R)} kPa · área da seção ${br(r.area, 3)} m²</p>`;
  h += `<details><summary>Forças (kN por metro)</summary><table><tr><th>Força</th><th>Fx</th><th>Fz</th></tr>${r.forcas.map((f) => `<tr><td>${f.nome}</td><td>${br(f.Fx)}</td><td>${br(f.Fz)}</td></tr>`).join("")}</table></details>`;
  $("resultado").innerHTML = h + r.avisos.map((a) => `<p class="nok">${esc(a)}</p>`).join("");
}

// ---------------------------------------------------------------- otimizador e execução
$("otimizar").onclick = async () => {
  $("otimizar").disabled = true; $("msg-otim").textContent = "calculando"; $("alternativas").innerHTML = "";
  try {
    const o = await api("/api/otimizar", { caso });
    $("msg-otim").textContent = `${o.combinacoes} seções calculadas, ${o.passam_muro} passam nas verificações do muro.` + (o.invalidas ? ` ${o.invalidas} não formam uma seção válida.` : "");
    if (!o.alternativas.length) { $("alternativas").innerHTML = '<p class="nok">Nenhuma seção das faixas passa em tudo. Aumente os máximos.</p>'; return; }
    $("alternativas").innerHTML = `<table><tr>${o.campos.map((c) => `<th>${c}</th>`).join("")}<th>área (m²)</th><th>tomb.</th><th>desl.</th><th>base</th><th>e/B</th><th>global</th><th></th></tr>` +
      o.alternativas.map((a, i) => `<tr>${o.campos.map((c) => `<td>${br(a.geometria[c])}</td>`).join("")}<td>${br(a.area, 3)}</td><td>${br(a.FS_o)}</td><td>${br(a.FS_s)}</td><td>${br(a.FS_b)}</td><td>${br(a.e_rel, 3)}</td><td>${br(a.FS_g)}</td><td><button data-usar="${i}">Usar esta</button></td></tr>`).join("") + "</table>";
    $$("[data-usar]").forEach((b) => { b.onclick = () => { Object.assign(caso.geometria, o.alternativas[b.dataset.usar].geometria); mostrarForma(); mudou(); $("msg-otim").textContent = "Seção levada para a aba Muro."; }; });
  } catch (e) { $("msg-otim").innerHTML = `<span class="nok">${esc(e.message)}</span>`; } finally { $("otimizar").disabled = false; }
};
async function rodar(geo5) {
  $("msg-rodar").textContent = ""; $("arquivos").innerHTML = $("comparacao").innerHTML = "";
  try { await api("/api/executar", { caso, geo5, otimizar: $("usar-otim").checked, senha: PLX ? $("senha").value : undefined }); acompanhar(); } catch (e) { $("msg-rodar").innerHTML = `<span class="nok">${esc(e.message)}</span>`; }
}
async function acompanhar() {
  const s = await api("/api/estado"), b = [$("so-memoria"), $("com-geo5")];
  b.forEach((x) => { x.disabled = s.rodando; });
  $("log").hidden = !s.log.length; $("log").textContent = s.log.join("\n"); $("log").scrollTop = 1e9;
  if (s.rodando) { $("msg-rodar").textContent = "Rodando"; setTimeout(acompanhar, 1200); return; }
  if (s.erro) { $("msg-rodar").innerHTML = `<span class="nok">${esc(s.erro)}</span>`; return; }
  if (!s.resultado) return;
  const r = s.resultado, nomes = { pdf: "Memória em PDF", docx: "Memória em Word", html: "Memória no navegador" };
  $("msg-rodar").innerHTML = r.ok ? '<span class="ok">O muro atende a todas as verificações.</span>' : '<span class="nok">O muro não atende a todas as verificações.</span>';
  $("arquivos").innerHTML = "<p>" + ["pdf", "docx", "html"].filter((k) => r.arquivos[k]).map((k) => `<a href="${r.arquivos[k]}" target="_blank">${nomes[k]}</a>`).join(" · ") + `</p><p class="dica">Pasta: ${esc(r.pasta)}</p>`;
  if (r.plaxis) $("comparacao").innerHTML = r.plaxis.map(rodadaPlaxis).join("");
  if (r.comparacao) $("comparacao").innerHTML = `<h2>Este cálculo × GEO5: ${r.comparacao.confere ? '<span class="ok">confere</span>' : r.comparacao.conhecida ? '<span class="ok">diferença conhecida, a favor da segurança</span>' : r.comparacao.parcelas ? '<span class="ok">resultados conferem, parcelas com pequena diferença</span>' : '<span class="nok">há diferença</span>'}</h2><table><tr><th>Grandeza</th><th>este cálculo</th><th>GEO5</th><th>diferença</th></tr>` +
    r.comparacao.linhas.map((l) => `<tr><td>${l.nome}</td><td>${br(l.app, l.casas)}</td><td>${br(l.geo5, l.casas)}</td><td class="${l.ok ? "" : "nok"}">${br(l.dif, 1)} %</td></tr>`).join("") + `</table><p class="dica">${esc(r.comparacao.nota)}</p>`;
}
function rodadaPlaxis(v) {
  const t = `<h2>PLAXIS 2D, ${v.modelo === "HS" ? "Hardening soil" : "Mohr-Coulomb"}</h2>`;
  if (v.erro) return t + `<p class="nok">${esc(v.erro)}</p>`;
  const u = v.fases.at(-1), F = v.forcas, x = caso, L = [`<tr><td>ΣMsf (fase Safety)</td><td>${br(v.FS)}</td><td>≥ ${br(x.FS_g)}</td><td>${situacao(v.verificacoes.global)}</td></tr>`];
  if (u) L.push(`<tr><td>Deslocamento horizontal do topo (mm)</td><td>${br(u.u_topo, 1)}</td><td>${x.plaxis.u_max ? "≤ " + br(x.plaxis.u_max, 1) : "só informa"}</td><td>${x.plaxis.u_max ? situacao(v.verificacoes.deslocamento) : ""}</td></tr>`);
  if (F && F.equilibrio && !F.instavel) for (const [n, k, e, w, s, c] of [["Tombamento", "FS_o", "FS_o", "tombamento", "≥", 2], ["Deslizamento", "FS_s", "FS_s", "deslizamento", "≥", 2], ["Excentricidade e/B", "e_rel", "e_adm", "excentricidade", "≤", 3], ["Capacidade de carga", "FS_b", "FS_b", "capacidade", "≥", 2]])
    L.push(`<tr><td>${n}, com as forças do PLAXIS</td><td>${F[k] == null ? "sem ação" : br(F[k], c)}</td><td>${s} ${br(x[e], c)}</td><td>${situacao(F.verificacoes[w])}</td></tr>`);
  return t + `<table><tr><th>Verificação</th><th>PLAXIS</th><th>exigido</th><th></th></tr>${L.join("")}</table>` + v.avisos.map((a) => `<p class="nok">${esc(a)}</p>`).join("");
}
if (PLX) $("abrir-plaxis").onclick = async () => {
  try { await api("/api/abrir_plaxis", { exe: caso.plaxis.exe, porta: caso.plaxis.porta, senha: $("senha").value }); $("msg-plaxis").textContent = "Abrindo. Espere a janela do PLAXIS carregar antes de calcular."; }
  catch (e) { $("msg-plaxis").innerHTML = `<span class="nok">${esc(e.message)}</span>`; }
};
$("so-memoria").onclick = () => rodar(false); $("com-geo5").onclick = () => rodar(true);

if (!PLX) SlideGlobal.iniciar({ botao: $("slide-global"), caso: () => caso, gravar: (c, mudou) => { if (mudou) abrir(c); else caso.slide = c.slide; } });

// ---------------------------------------------------------------- abas, arquivos, início
$$("#abas button").forEach((b) => { b.onclick = () => { $$("#abas button").forEach((x) => x.classList.toggle("ativa", x === b)); $$(".aba").forEach((a) => { a.hidden = a.id !== "aba-" + b.dataset.aba; }); if (b.dataset.aba === "otimizador") mostrarForma(); }; });
$("mais-camada").onclick = () => { document.querySelector("#camadas tbody").append(linhaCamada({ ...caso.camadas.at(-1), nome: `Camada ${caso.camadas.length + 1}` })); lerCamadas(); mudou(); };
$("salvar").onclick = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(caso, null, 1)], { type: "application/json" })); a.download = (caso.nome || "muro").replace(/[^\p{L}\d-]+/gu, "_") + ".json"; a.click(); };
$("abrir").onclick = () => $("arquivo").click();
$("arquivo").onchange = async (e) => { try { abrir(JSON.parse(await e.target.files[0].text())); } catch (err) { $("erro").hidden = false; $("erro").textContent = "Não consegui ler o arquivo: " + err.message; } e.target.value = ""; };
$("exemplo").onchange = () => abrir(exemplos[$("exemplo").value].caso);
(async () => {
  [cat, exemplos] = await Promise.all([api("/api/catalogo"), api("/api/exemplos")]);
  figuras($("formas"), cat.formas, false, escolherForma); figuras($("terrenos"), cat.terrenos, true, escolherTerreno);
  $("exemplo").innerHTML = exemplos.map((x, i) => `<option value="${i}">${esc(x.nome)}</option>`).join("");
  abrir(exemplos[0].caso); acompanhar();
})();
