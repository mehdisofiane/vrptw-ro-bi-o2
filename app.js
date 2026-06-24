/* ════════════════════════════════════════════════════════════
   O2 IDF — VRPTW · Interactions & Simulated Annealing visualizer
   ════════════════════════════════════════════════════════════ */

// ─── Nav burger ───────────────────────────────────────────
const burger = document.getElementById('burger');
const navLinks = document.getElementById('navLinks');
if (burger) burger.addEventListener('click', () => navLinks.classList.toggle('open'));
document.querySelectorAll('.nav-links a').forEach(a =>
  a.addEventListener('click', () => navLinks.classList.remove('open')));

// ─── Reveal on scroll ─────────────────────────────────────
const revObs = new IntersectionObserver((entries) => {
  entries.forEach(e => { if (e.isIntersecting) e.target.classList.add('in'); });
}, { threshold: 0.12 });
document.querySelectorAll('.reveal').forEach(el => revObs.observe(el));

// ─── Counter animation ────────────────────────────────────
function animateCount(el) {
  const target = parseFloat(el.dataset.count);
  const dec = el.dataset.dec ? parseInt(el.dataset.dec) : 0;
  const suffix = el.dataset.suffix || '';
  let cur = 0;
  const dur = 1400, t0 = performance.now();
  function tick(t) {
    const p = Math.min((t - t0) / dur, 1);
    const e = 1 - Math.pow(1 - p, 3);
    cur = target * e;
    el.textContent = cur.toFixed(dec) + suffix;
    if (p < 1) requestAnimationFrame(tick);
    else el.textContent = target.toFixed(dec) + suffix;
  }
  requestAnimationFrame(tick);
}
const countObs = new IntersectionObserver((entries) => {
  entries.forEach(e => { if (e.isIntersecting) { animateCount(e.target); countObs.unobserve(e.target); } });
}, { threshold: 0.6 });
document.querySelectorAll('[data-count]').forEach(el => countObs.observe(el));

// ─── Tabs (generic) ───────────────────────────────────────
function initTabGroup(groupSel) {
  document.querySelectorAll(groupSel).forEach(group => {
    const tabs = group.querySelectorAll('[data-tab]');
    tabs.forEach(tab => {
      tab.addEventListener('click', () => {
        const id = tab.dataset.tab;
        const scope = tab.closest('[data-tabscope]') || document;
        scope.querySelectorAll('[data-tab]').forEach(t => t.classList.remove('active'));
        scope.querySelectorAll('[data-panel]').forEach(p => p.classList.remove('active'));
        tab.classList.add('active');
        const panel = scope.querySelector(`[data-panel="${id}"]`);
        if (panel) panel.classList.add('active');
      });
    });
  });
}
initTabGroup('[data-tabscope]');

// ─── Flow stages (pipeline) ───────────────────────────────
document.querySelectorAll('.flow-stage').forEach(stage => {
  stage.addEventListener('click', () => {
    const wasActive = stage.classList.contains('active');
    document.querySelectorAll('.flow-stage').forEach(s => s.classList.remove('active'));
    if (!wasActive) stage.classList.add('active');
  });
});

// ─── PBI tabs ─────────────────────────────────────────────
document.querySelectorAll('.pbi-tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.pbi-tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.pbi-panel').forEach(p => p.classList.remove('active'));
    tab.classList.add('active');
    document.querySelector(`.pbi-panel[data-pbi="${tab.dataset.pbitab}"]`).classList.add('active');
  });
});

// ─── Copy code ────────────────────────────────────────────
function copyCode(btn) {
  const pre = btn.closest('.code').querySelector('pre');
  navigator.clipboard.writeText(pre.innerText).then(() => {
    showToast('Code copié ✓');
    btn.textContent = 'copié ✓';
    setTimeout(() => btn.textContent = 'copier', 1800);
  });
}
function showToast(msg) {
  let t = document.getElementById('toast');
  if (!t) { t = document.createElement('div'); t.id = 'toast'; t.className = 'toast'; document.body.appendChild(t); }
  t.textContent = msg; t.classList.add('show');
  clearTimeout(t._t); t._t = setTimeout(() => t.classList.remove('show'), 2000);
}

/* ════════════════════════════════════════════════════════════
   SIMULATED ANNEALING — Live VRPTW visualizer
   30 hôpitaux IDF (positions normalisées) + 3 dépôts
   ════════════════════════════════════════════════════════════ */
(function () {
  const canvas = document.getElementById('saCanvas');
  const chart = document.getElementById('saChart');
  if (!canvas || !chart) return;
  const ctx = canvas.getContext('2d');
  const cctx = chart.getContext('2d');

  // Hôpitaux IDF — coordonnées GPS réelles normalisées dans [0,1]
  const RAW = [
    [48.8808,2.3553],[48.8738,2.3654],[48.8978,2.3299],[48.8394,2.3640],[48.8456,2.3157],
    [48.8360,2.3396],[48.8530,2.3488],[48.8667,2.4010],[48.8487,2.3889],[48.8456,2.3956],
    [48.7833,2.4500],[48.9369,2.3572],[48.9022,2.4833],[48.9333,2.5167],[48.8667,2.4500],
    [48.7981,2.2617],[48.9236,2.2583],[48.8667,2.2167],[48.7917,2.2583],[48.8333,2.2333],
    [48.6167,2.4667],[48.6981,2.2967],[48.6917,2.3833],[48.5417,2.6583],[48.4081,2.7017],
    [49.0500,2.0833],[48.9500,2.2500],[48.8000,2.1167],[48.9333,2.0500],[48.9917,1.7167]
  ];
  const DEPOTS = [[48.9167,2.3000],[48.6167,2.5833],[49.0333,2.0667]];

  // Normalisation
  let allLat = RAW.concat(DEPOTS).map(p=>p[0]);
  let allLon = RAW.concat(DEPOTS).map(p=>p[1]);
  const minLat=Math.min(...allLat), maxLat=Math.max(...allLat);
  const minLon=Math.min(...allLon), maxLon=Math.max(...allLon);
  const PAD = 0.10;
  function norm(lat,lon){
    const x = PAD + (1-2*PAD)*(lon-minLon)/(maxLon-minLon);
    const y = PAD + (1-2*PAD)*(1-(lat-minLat)/(maxLat-minLat));
    return [x,y];
  }
  const H = RAW.map(norm);
  const D = DEPOTS.map(norm);
  const DEPOT_COLORS = ['#bd93f9','#50fa7b','#ff8c69'];

  // Demandes + criticité (déterministe)
  const demande = H.map((_,i)=> 0.5 + ((i*37)%10)/12 );
  const critique = H.map((_,i)=> (i*53)%10 < 2 );
  const CAP = 3.2; // capacité par véhicule (unités normalisées)

  function dist(a,b){ const dx=a[0]-b[0],dy=a[1]-b[1]; return Math.sqrt(dx*dx+dy*dy); }

  // Solution = array of routes; route = {depot, list:[hopIdx...]}
  const NVEH = 6;
  function initSolution(){
    const order = [...Array(H.length).keys()].sort((a,b)=> (critique[b]?1:0)-(critique[a]?1:0));
    const routes = Array.from({length:NVEH},(_,k)=>({depot:k%3, list:[], load:0}));
    for (const h of order){
      // best fit
      let best=-1, bestRem=1e9;
      for (let k=0;k<NVEH;k++){
        const rem = CAP - routes[k].load;
        if (rem >= demande[h] && rem < bestRem){ best=k; bestRem=rem; }
      }
      if (best<0){ best = routes.reduce((m,r,k,arr)=> (CAP-r.load)>(CAP-arr[m].load)?k:m,0); }
      routes[best].list.push(h); routes[best].load += demande[h];
    }
    return routes;
  }
  function routeNodes(r){ return [D[r.depot], ...r.list.map(h=>H[h]), D[r.depot]]; }
  function cost(routes){
    let c=0, used=0;
    for (const r of routes){
      if (!r.list.length) continue;
      used++;
      const nodes = routeNodes(r);
      for (let i=0;i<nodes.length-1;i++) c += dist(nodes[i],nodes[i+1]);
      if (r.load > CAP) c += (r.load-CAP)*8;
      r.list.forEach((h,pos)=>{ if (critique[h] && pos>2) c += 0.4; });
    }
    return c*100 + used*3;
  }
  function clone(routes){ return routes.map(r=>({depot:r.depot,list:[...r.list],load:r.load})); }

  function neighbor(routes){
    const s = clone(routes);
    const op = Math.random();
    const nonEmpty = s.map((r,k)=>k).filter(k=>s[k].list.length);
    if (nonEmpty.length<1) return s;
    if (op<0.4){ // relocate
      const r1 = nonEmpty[Math.floor(Math.random()*nonEmpty.length)];
      if (!s[r1].list.length) return s;
      const pos = Math.floor(Math.random()*s[r1].list.length);
      const h = s[r1].list[pos], d = demande[h];
      const cand = [];
      for (let k=0;k<NVEH;k++) if (k!==r1 && (CAP-s[k].load)>=d) cand.push(k);
      if (!cand.length) return s;
      const r2 = cand[Math.floor(Math.random()*cand.length)];
      s[r1].list.splice(pos,1); s[r1].load-=d;
      s[r2].list.splice(Math.floor(Math.random()*(s[r2].list.length+1)),0,h); s[r2].load+=d;
    } else if (op<0.7){ // 2-opt
      const valid = nonEmpty.filter(k=>s[k].list.length>=3);
      if (!valid.length) return s;
      const r = valid[Math.floor(Math.random()*valid.length)];
      const L = s[r].list; const i=Math.floor(Math.random()*(L.length-1));
      const j = i+1+Math.floor(Math.random()*(L.length-i-1));
      const seg = L.slice(i,j+1).reverse(); s[r].list = L.slice(0,i).concat(seg, L.slice(j+1));
    } else { // swap
      if (nonEmpty.length<2) return s;
      const r1=nonEmpty[Math.floor(Math.random()*nonEmpty.length)];
      let r2=nonEmpty[Math.floor(Math.random()*nonEmpty.length)]; if(r2===r1) return s;
      const p1=Math.floor(Math.random()*s[r1].list.length), p2=Math.floor(Math.random()*s[r2].list.length);
      const h1=s[r1].list[p1], h2=s[r2].list[p2];
      if (s[r1].load-demande[h1]+demande[h2]<=CAP && s[r2].load-demande[h2]+demande[h1]<=CAP){
        s[r1].list[p1]=h2; s[r2].list[p2]=h1;
        s[r1].load += demande[h2]-demande[h1]; s[r2].load += demande[h1]-demande[h2];
      }
    }
    return s;
  }

  // State
  let cur, curCost, best, bestCost, T, iter, running=false, raf;
  const T0=2.0, TMIN=0.01, ALPHA=0.9985, MAXIT=4000;
  let history=[];

  function resetSA(){
    cur=initSolution(); curCost=cost(cur); best=clone(cur); bestCost=curCost;
    T=T0; iter=0; history=[curCost];
    draw(); drawChart(); updateReadout();
  }

  function stepSA(n){
    for (let s=0;s<n && iter<MAXIT && T>TMIN;s++){
      const cand=neighbor(cur); const cc=cost(cand); const d=cc-curCost;
      if (d<0 || Math.random()<Math.exp(-d/T)){ cur=cand; curCost=cc; if(cc<bestCost){best=clone(cand);bestCost=cc;} }
      T*=ALPHA; iter++;
      if (iter%8===0) history.push(curCost);
    }
  }

  // ─── Drawing ───────────────────────────────────────────
  function fit(){
    const w = canvas.clientWidth; canvas.width=w; canvas.height=Math.round(w*0.72);
    const cw = chart.clientWidth; chart.width=cw; chart.height=Math.round(cw*0.62);
  }
  function px(p){ return [p[0]*canvas.width, p[1]*canvas.height]; }

  function draw(){
    const W=canvas.width, Hh=canvas.height;
    ctx.clearRect(0,0,W,Hh);
    // routes
    const sol = running ? cur : best;
    sol.forEach((r,k)=>{
      if (!r.list.length) return;
      const nodes=routeNodes(r);
      ctx.beginPath();
      ctx.strokeStyle = DEPOT_COLORS[r.depot]+'cc';
      ctx.lineWidth = 2; ctx.lineJoin='round';
      nodes.forEach((nd,i)=>{ const [x,y]=px(nd); i?ctx.lineTo(x,y):ctx.moveTo(x,y); });
      ctx.stroke();
    });
    // hôpitaux
    H.forEach((h,i)=>{
      const [x,y]=px(h);
      ctx.beginPath();
      const rad = 4 + demande[i]*3;
      ctx.arc(x,y,rad,0,Math.PI*2);
      ctx.fillStyle = critique[i] ? '#ff4757' : '#4a9eff';
      ctx.fill();
      ctx.strokeStyle='#081320'; ctx.lineWidth=1.5; ctx.stroke();
    });
    // dépôts
    D.forEach((d,k)=>{
      const [x,y]=px(d);
      ctx.fillStyle=DEPOT_COLORS[k];
      ctx.fillRect(x-6,y-6,12,12);
      ctx.strokeStyle='#fff'; ctx.lineWidth=2; ctx.strokeRect(x-6,y-6,12,12);
    });
  }

  function drawChart(){
    const W=chart.width, Hh=chart.height;
    cctx.clearRect(0,0,W,Hh);
    const pad=28;
    // axes
    cctx.strokeStyle='rgba(255,255,255,0.15)'; cctx.lineWidth=1;
    cctx.beginPath(); cctx.moveTo(pad,8); cctx.lineTo(pad,Hh-pad); cctx.lineTo(W-8,Hh-pad); cctx.stroke();
    if (history.length<2) return;
    const mx=Math.max(...history), mn=Math.min(...history);
    const rng=(mx-mn)||1;
    cctx.beginPath(); cctx.strokeStyle='#00b4d8'; cctx.lineWidth=2;
    history.forEach((v,i)=>{
      const x=pad+(W-pad-8)*(i/(history.length-1));
      const y=8+(Hh-pad-8)*((v-mn)/rng);
      i?cctx.lineTo(x,y):cctx.moveTo(x,y);
    });
    cctx.stroke();
    // label
    cctx.fillStyle='#8aa0b8'; cctx.font='11px monospace';
    cctx.fillText('coût', pad+4, 18);
    cctx.fillText('itérations →', W-90, Hh-8);
  }

  function updateReadout(){
    document.getElementById('saIter').textContent = iter;
    document.getElementById('saTemp').textContent = T.toFixed(3);
    document.getElementById('saCost').textContent = Math.round(running?curCost:bestCost);
    document.getElementById('saBest').textContent = Math.round(bestCost);
  }

  function loop(){
    if (!running) return;
    stepSA(20);
    draw(); drawChart(); updateReadout();
    if (iter>=MAXIT || T<=TMIN){ running=false; document.getElementById('saRun').textContent='▶ Lancer'; draw(); return; }
    raf=requestAnimationFrame(loop);
  }

  let _inited=false;
  function ensureInit(){
    if(!_inited || cur===undefined || isNaN(curCost)){
      fit(); resetSA(); _inited=true;
    }
  }

  // Controls
  document.getElementById('saRun').addEventListener('click', function(){
    ensureInit();
    if (running){ running=false; this.textContent='▶ Reprendre'; cancelAnimationFrame(raf); }
    else { if (iter>=MAXIT||T<=TMIN) resetSA(); running=true; this.textContent='⏸ Pause'; loop(); }
  });
  document.getElementById('saReset').addEventListener('click', function(){
    running=false; cancelAnimationFrame(raf);
    document.getElementById('saRun').textContent='▶ Lancer';
    fit(); resetSA(); _inited=true;
  });

  window.addEventListener('resize', ()=>{ if(_inited){fit();draw();drawChart();} });
  // init when canvas becomes visible
  const io=new IntersectionObserver((es)=>{
    es.forEach(e=>{ if(e.isIntersecting){ ensureInit(); io.disconnect(); } });
  },{threshold:0.2});
  io.observe(canvas);
  // safety fallback: init after layout settles
  setTimeout(()=>{ if(canvas.clientWidth>0) ensureInit(); }, 500);
})();
