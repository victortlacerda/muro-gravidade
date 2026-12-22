// Vista 3D do muro: o corte extrudado, como a do GEO5 (face do muro em cinza, corte do muro em vermelho, solo em amarelo,
// eixos e nós numerados). Canvas 2D com projeção própria; nada de biblioteca. Vista3D.desenhar(canvas, modelo).
"use strict";
(function () {
  const SOLOS = ["#f6dd8a", "#dcb98a", "#c9d3a0", "#d9c3d6", "#b9cfd9", "#e6c4b0"];
  const st = { giro: 35, altura: 24, zoom: 1, m: null, cv: null };
  const rad = (g) => g * Math.PI / 180;

  function cortar(p, z, abaixo) {
    const s = abaixo ? 1 : -1, out = [];
    p.forEach(([x0, z0], i) => {
      const [x1, z1] = p[(i + 1) % p.length], a = s * (z0 - z), b = s * (z1 - z);
      if (a >= 0) out.push([x0, z0]);
      if (a * b < 0) out.push([x0 + a / (a - b) * (x1 - x0), z]);
    });
    return out;
  }

  function desenhar(cv, m) {
    if (!st.cv) {
      st.cv = cv; let ant = null;
      cv.addEventListener("pointerdown", (e) => { ant = [e.clientX, e.clientY]; cv.setPointerCapture(e.pointerId); });
      cv.addEventListener("pointermove", (e) => {
        if (!ant) return;
        st.giro = Math.max(-80, Math.min(80, st.giro + (e.clientX - ant[0]) * 0.4));
        st.altura = Math.max(0, Math.min(80, st.altura + (e.clientY - ant[1]) * 0.4));
        ant = [e.clientX, e.clientY]; render();
      });
      cv.addEventListener("pointerup", () => { ant = null; });
      cv.addEventListener("wheel", (e) => { e.preventDefault(); st.zoom = Math.max(0.5, Math.min(4, st.zoom * (e.deltaY < 0 ? 1.1 : 0.9))); render(); }, { passive: false });
      cv.addEventListener("dblclick", () => { Object.assign(st, { giro: 35, altura: 24, zoom: 1 }); render(); });
      new ResizeObserver(render).observe(cv);
    }
    st.m = m; render();
  }

  function render() {
    const m = st.m, cv = st.cv; if (!m || !cv.clientWidth) return;
    const W = cv.clientWidth, Hh = cv.clientHeight, dpr = window.devicePixelRatio || 1;
    cv.width = W * dpr; cv.height = Hh * dpr;
    const g = cv.getContext("2d"); g.scale(dpr, dpr); g.lineJoin = "round";
    const H = m.zr, x0 = m.xt - 0.7 * H, ult = m.terreno[m.terreno.length - 1], x1 = Math.max(m.xr, m.terreno.length > 2 ? ult[0] : 0) + 0.8 * H, zb = 1.35 * H, L = 1.4 * H;
    const zt = (x) => { const t = m.terreno; let k = 0; for (let i = 0; i < t.length - 1; i++) if (t[i][0] <= x + 1e-9 && t[i + 1][0] > t[i][0]) k = i; const [a, b] = [t[k], t[k + 1]]; return a[1] + (x - a[0]) * (b[1] - a[1]) / (b[0] - a[0]); };
    const tras = [...m.terreno.filter((p) => p[0] < x1), [x1, zt(x1)]];
    const face = m.face.filter((p) => p[1] < m.zf - 1e-9);
    let xf = null;
    m.face.forEach((p, i) => { const q = m.face[i + 1]; if (xf === null && q && q[1] > p[1] && p[1] <= m.zf + 1e-9 && m.zf <= q[1] + 1e-9) xf = p[0] + (m.zf - p[1]) * (q[0] - p[0]) / (q[1] - p[1]); });
    face.push([xf ?? m.xt, m.zf]);
    // topo do muro ao terreno, quando o terreno fica abaixo do topo (h > 0)
    const topo = [];
    m.pts.forEach((p, i) => { if (i < m.pts.length - m.face.length && p[1] < tras[0][1] - 1e-9) topo.push(p); });
    if (!topo.length) topo.push([0, 0]);
    const alto = tras[0][1] > 1e-9 ? [...topo, tras[0]] : [[0, 0]];
    // y: 0 no corte da frente, L no fundo. Câmera: gira em torno da vertical e inclina
    const c = Math.cos(rad(st.giro)), s = Math.sin(rad(st.giro)), ca = Math.cos(rad(st.altura)), sa = Math.sin(rad(st.altura));
    const P = ([x, z], y) => [x * c + y * -s, z * ca - (y * c + x * s) * sa];
    const sup = [];
    const faceta = (p, q, cor, borda, lw) => {
      // só o que aparece: normal para fora (o sólido fica à direita de quem percorre p → q)
      const n = [q[1] - p[1], -(q[0] - p[0])];                       // (x, z)
      const v = n[0] * (-s) * ca + n[1] * (-sa);                     // câmera vem da frente e de cima
      if (v * 1 <= 1e-9 && !(Math.abs(v) < 1e-9)) { /* escondida */ return; }
      sup.push({ pts: [P(p, 0), P(q, 0), P(q, L), P(p, L)], cor, borda, lw, d: ((p[0] + q[0]) / 2) * s * ca - (p[1] + q[1]) / 2 * sa });
    };
    const lista = [[[x0, m.zf], face[face.length - 1], "solo"]];
    for (let i = face.length - 1; i > 0; i--) lista.push([face[i], face[i - 1], "muro"]);
    lista.push([face[0], alto[0], "muro"]);
    for (let i = 0; i < alto.length - 1; i++) lista.push([alto[i], alto[i + 1], "muro"]);
    for (let i = 0; i < tras.length - 1; i++) lista.push([tras[i], tras[i + 1], "solo"]);
    for (const [p, q, t] of lista) faceta(p, q, t === "solo" ? "#efe0a8" : Math.abs(p[1] - q[1]) < 1e-9 ? "#dcdee2" : "#c0c3c9", t === "solo" ? "#8a6d3b" : "#d32f2f", t === "solo" ? 0.8 : 1.4);
    if (s > 0) sup.push({ pts: [P([x0, m.zf], 0), P([x0, zb], 0), P([x0, zb], L), P([x0, m.zf], L)], cor: "#d8c48c", borda: "#8a6d3b", lw: 0.8, d: -1e9 });
    if (s < 0) sup.push({ pts: [P([x1, zt(x1)], 0), P([x1, zb], 0), P([x1, zb], L), P([x1, zt(x1)], L)], cor: "#d8c48c", borda: "#8a6d3b", lw: 0.8, d: -1e9 });
    sup.sort((a, b) => b.d - a.d);
    const corte = [];
    const solo = [[x0, m.zf], ...face.slice().reverse(), ...alto, ...tras, [x1, zb], [x0, zb]];
    const ztopo = Math.min(...tras.map((p) => p[1]), 0);
    m.camadas.forEach((cm, i) => {
      const a = i ? cm.z_topo : ztopo - 1, b = Math.min(cm.z_base, zb);
      if (a < zb) corte.push({ pts: cortar(cortar(solo, a, true), b, false).map((p) => P(p, 0)), cor: SOLOS[i % SOLOS.length], borda: "#8a6d3b", lw: 0.8 });
    });
    corte.push({ pts: m.pts.map((p) => P(p, 0)), cor: "#ef5350", borda: "#7f0000", lw: 1.6 });
    const todos = [...sup, ...corte].flatMap((q) => q.pts), X = todos.map((p) => p[0]), Y = todos.map((p) => p[1]);
    const [ax, bx, ay, by] = [Math.min(...X), Math.max(...X), Math.min(...Y), Math.max(...Y)];
    const k = st.zoom * Math.min((W - 24) / (bx - ax), (Hh - 24) / (by - ay));
    const S = ([x, y]) => [W / 2 + (x - (ax + bx) / 2) * k, Hh / 2 + (y - (ay + by) / 2) * k];
    for (const q of [...sup, ...corte]) {
      if (q.pts.length < 3) continue;
      g.beginPath(); q.pts.forEach((p, i) => { const [x, y] = S(p); i ? g.lineTo(x, y) : g.moveTo(x, y); }); g.closePath();
      g.fillStyle = q.cor; g.fill(); g.strokeStyle = q.borda; g.lineWidth = q.lw; g.stroke();
    }
    g.font = "11px Segoe UI, Arial"; g.fillStyle = "#0d1b7a";
    m.pts.forEach((p, i) => { const [x, y] = S(P(p, 0)); g.beginPath(); g.arc(x, y, 2.8, 0, 7); g.fill(); g.fillText(i + 1, x + 5, y - 5); });
    g.strokeStyle = g.fillStyle = "#111"; g.lineWidth = 1.4;
    for (const [q, n] of [[[0.25 * H, 0], "x"], [[0, 0.25 * H], "z"]]) {
      const a = S(P([0, 0], 0)), b = S(P(q, 0)), t = Math.atan2(b[1] - a[1], b[0] - a[0]);
      g.beginPath(); g.moveTo(...a); g.lineTo(...b); g.stroke();
      g.beginPath(); g.moveTo(...b); g.lineTo(b[0] - 8 * Math.cos(t - 0.4), b[1] - 8 * Math.sin(t - 0.4)); g.lineTo(b[0] - 8 * Math.cos(t + 0.4), b[1] - 8 * Math.sin(t + 0.4)); g.fill();
      g.fillText(n, b[0] + 5, b[1] + 4);
    }
  }
  window.Vista3D = { desenhar, cortar, SOLOS };
})();
