"use strict";
const $ = (id) => document.getElementById(id), $$ = (s) => [...document.querySelectorAll(s)];
const br = (v, c = 2) => v == null ? "–" : Number(v).toLocaleString("pt-BR", { minimumFractionDigits: c, maximumFractionDigits: c });
const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const COLS = ["nome", "espessura", "gamma", "gamma_sat", "phi", "c", "delta", "E", "nu"];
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
  mostrarForma(); mostrarTerreno(); condicoes(); mudou();
}
function condicoes() {
  $$("[data-se]").forEach((l) => { l.hidden = l.dataset.se !== caso.material.tipo; });
  $$("[data-fd]").forEach((l) => { l.hidden = !l.dataset.fd.split(" ").includes(caso.fundacao.tipo); });
  $("campo-R").hidden = caso.R_modo !== "informada";
}
document.addEventListener("input", (e) => {
  const d = e.target.dataset; if (!caso || !d) return;
  const v = valor(e.target);
  if (d.c) caso[d.c] = v; else if (d.g) caso.geometria[d.g] = v; else if (d.t) caso.terreno[d.t] = v; else if (d.m) caso.material[d.m] = v;
  else if (d.f) caso.ff[d.f] = v; else if (d.d) caso.fundacao[d.d] = v; else if (d.k) lerCamadas();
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
    $("medidas").textContent = `largura da base B = ${br(m.B)} m · altura total ${br(Math.max(m.zt, m.zr))} m`;
    $("veredito").textContent = "calculando"; $("veredito").className = "dica";
    const r = await api("/api/calcular", { caso });
    if (n === pedido) mostrarResultado(r);
  } catch (e) {
    if (n !== pedido) return;
    $("erro").hidden = false; $("erro").textContent = e.message; $("resultado").innerHTML = ""; $("veredito").textContent = "";
  }
}
function secao(m) {
  const H = m.zr, x0 = m.xt - 0.55 * H, ult = m.terreno.at(-1), x1 = Math.max(m.xr, m.terreno.length > 2 ? ult[0] : 0) + 0.7 * H, zb = 1.3 * H;
  const a = m.terreno.at(-2), zf = a[1] + (x1 - a[0]) * (ult[1] - a[1]) / (ult[0] - a[0]);
  const tras = [...m.terreno.filter((p) => p[0] < x1), [x1, zf]], zt = Math.min(0, ...tras.map((p) => p[1])) - 0.16 * H;
  const k = 560 / (x1 - x0), W = 560, Hh = (zb - zt) * k, S = ([x, z]) => `${((x - x0) * k).toFixed(1)},${((z - zt) * k).toFixed(1)}`, P = (l) => l.map(S).join(" ");
  const solo = [[x0, m.zf], [0, m.zf], [0, 0], ...tras, [x1, zb], [x0, zb]];
  let s = `<svg viewBox="0 0 ${W} ${Hh.toFixed(0)}" font-family="Segoe UI,Arial" font-size="11"><defs><clipPath id="cs"><polygon points="${P(solo)}"/></clipPath></defs><g clip-path="url(#cs)">`;
  m.camadas.forEach((c, i) => {
    const t = i ? c.z_topo : zt, b = Math.min(c.z_base, zb);
    if (t < zb) s += `<polygon points="${P([[x0, t], [x1, t], [x1, b], [x0, b]])}" fill="${Vista3D.SOLOS[i % 6]}" stroke="#a58a55" stroke-width=".6"/>`;
  });
  s += `</g><polyline points="${P(tras)}" fill="none" stroke="#5d4037" stroke-width="1.6"/><polygon points="${P(m.pts)}" fill="#bfc3c9" stroke="#111" stroke-width="1.5"/>`;
  m.camadas.forEach((c, i) => { const t = Math.max(i ? c.z_topo : 0, 0); if (t < zb - 0.05 * H) s += `<text x="${W - 6}" y="${((t - zt) * k + 14).toFixed(1)}" text-anchor="end">${esc(c.nome)}</text>`; });
  for (const [h, xa, xb] of [[m.h1, 0, x1], [m.h2, x0, m.xt]]) if (h < zb) s += `<polyline points="${P([[xa, h], [xb, h]])}" stroke="#1565c0" stroke-width="1.4" stroke-dasharray="7 4"/><text x="${((xa ? (xa + xb) / 2 : xb * 0.6) - x0) * k}" y="${(h - zt) * k + 12}" fill="#1565c0">NA</text>`;
  if (m.q > 0) for (let i = 0; i < 12; i++) {
    const x = 0.05 + (x1 - 0.1) * i / 11, t = tras.findLastIndex((p) => p[0] <= x), p = tras[Math.min(t, tras.length - 2)], q = tras[Math.min(t, tras.length - 2) + 1], z = p[1] + (x - p[0]) * (q[1] - p[1]) / (q[0] - p[0]);
    const [X, Z] = [(x - x0) * k, (z - zt) * k]; s += `<path d="M${X} ${Z - 20}V${Z - 3}m-3 -5l3 5l3 -5" stroke="#c62828" fill="none"/>`;
  }
  m.pts.forEach((p, i) => { const [x, y] = S(p).split(",").map(Number); s += `<circle cx="${x}" cy="${y}" r="2.6" fill="#0d1b7a"/><text x="${x + 5}" y="${y - 4}" fill="#0d1b7a">${i + 1}</text>`; });
  $("secao").innerHTML = s + "</svg>";
}
const situacao = (b) => `<span class="${b ? "ok" : "nok"}">${b ? "atende" : "não atende"}</span>`;
function mostrarResultado(r) {
  $("veredito").textContent = r.ok ? "atende a tudo" : "não atende"; $("veredito").className = r.ok ? "ok" : "nok";
  const v = r.verificacoes, L = [];
  const lin = (n, a, b, ok, c = 2, sinal = "≥") => L.push(`<tr><td>${n}</td><td>${a == null ? "sem ação" : br(a, c)}</td><td>${sinal} ${br(b, c)}</td><td>${situacao(ok)}</td></tr>`);
  if (r.instavel) L.push(`<tr><td>Tombamento</td><td>${br(r.FS_o)}</td><td>≥ ${br(r.exigido.FS_o)}</td><td>${situacao(false)}</td></tr>`);
  else {
    lin("Tombamento", r.FS_o, r.exigido.FS_o, v.tombamento); lin("Deslizamento", r.FS_s, r.exigido.FS_s, v.deslizamento);
    lin("Excentricidade e/d", r.e_rel, r.exigido.e_adm, v.excentricidade, 3, "≤"); lin("Capacidade de carga", r.FS_b, r.exigido.FS_b, v.capacidade);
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
    $("msg-otim").textContent = `${o.combinacoes} seções calculadas, ${o.passam_muro} passam nas verificações do muro.`;
    if (!o.alternativas.length) { $("alternativas").innerHTML = '<p class="nok">Nenhuma seção das faixas passa em tudo. Aumente os máximos.</p>'; return; }
    $("alternativas").innerHTML = `<table><tr>${o.campos.map((c) => `<th>${c}</th>`).join("")}<th>área (m²)</th><th>tomb.</th><th>desl.</th><th>base</th><th>e/d</th><th>global</th><th></th></tr>` +
      o.alternativas.map((a, i) => `<tr>${o.campos.map((c) => `<td>${br(a.geometria[c])}</td>`).join("")}<td>${br(a.area, 3)}</td><td>${br(a.FS_o)}</td><td>${br(a.FS_s)}</td><td>${br(a.FS_b)}</td><td>${br(a.e_rel, 3)}</td><td>${br(a.FS_g)}</td><td><button data-usar="${i}">Usar esta</button></td></tr>`).join("") + "</table>";
    $$("[data-usar]").forEach((b) => { b.onclick = () => { Object.assign(caso.geometria, o.alternativas[b.dataset.usar].geometria); mostrarForma(); mudou(); $("msg-otim").textContent = "Seção levada para a aba Muro."; }; });
  } catch (e) { $("msg-otim").innerHTML = `<span class="nok">${esc(e.message)}</span>`; } finally { $("otimizar").disabled = false; }
};
async function rodar(geo5) {
  $("msg-rodar").textContent = ""; $("arquivos").innerHTML = $("comparacao").innerHTML = "";
  try { await api("/api/executar", { caso, geo5, otimizar: $("usar-otim").checked }); acompanhar(); } catch (e) { $("msg-rodar").innerHTML = `<span class="nok">${esc(e.message)}</span>`; }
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
  if (r.comparacao) $("comparacao").innerHTML = `<h2>Este cálculo × GEO5: ${r.comparacao.confere ? '<span class="ok">confere</span>' : '<span class="nok">há diferença</span>'}</h2><table><tr><th>Grandeza</th><th>este cálculo</th><th>GEO5</th><th>diferença</th></tr>` +
    r.comparacao.linhas.map((l) => `<tr><td>${l.nome}</td><td>${br(l.app, l.casas)}</td><td>${br(l.geo5, l.casas)}</td><td class="${l.ok ? "" : "nok"}">${br(l.dif, 1)} %</td></tr>`).join("") + "</table>";
}
$("so-memoria").onclick = () => rodar(false); $("com-geo5").onclick = () => rodar(true);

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
