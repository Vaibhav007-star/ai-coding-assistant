import { AstExplorer3D } from '/static/js/ast3d.js';

const els = {
  corpusPill: document.getElementById('corpusPill'),
  kpiSnippets: document.getElementById('kpiSnippets'),
  kpiValid: document.getElementById('kpiValid'),
  kpiLoc: document.getElementById('kpiLoc'),
  kpiComp: document.getElementById('kpiComp'),
  searchForm: document.getElementById('searchForm'),
  queryInput: document.getElementById('queryInput'),
  codeResults: document.getElementById('codeResults'),
  codeEditor: document.getElementById('codeEditor'),
  analyzeBtn: document.getElementById('analyzeBtn'),
  astStats: document.getElementById('astStats'),
  warnList: document.getElementById('warnList'),
  modeAstBtn: document.getElementById('modeAstBtn'),
  modeCorpusBtn: document.getElementById('modeCorpusBtn'),
  threeSub: document.getElementById('threeSub'),
  hover3d: document.getElementById('hover3d'),
  gitList: document.getElementById('gitList'),
  themeBtn: document.getElementById('themeBtn'),
};

let ast3d = null;

function esc(s) {
  return String(s ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
}

async function init() {
  ast3d = new AstExplorer3D(
    document.getElementById('ast3d'),
    (msg) => { els.hover3d.textContent = msg; }
  );

  const [metrics, manifold, gitInfo] = await Promise.all([
    fetch('/api/metrics').then((r) => r.json()),
    fetch('/api/manifold').then((r) => r.json()),
    fetch('/api/git/inspect').then((r) => r.json()),
  ]);

  els.corpusPill.textContent = `${metrics.total_snippets.toLocaleString()} Python snippets`;
  els.kpiSnippets.textContent = metrics.total_snippets.toLocaleString();
  els.kpiValid.textContent = `${(metrics.ast_valid_rate * 100).toFixed(1)}%`;
  els.kpiLoc.textContent = `${metrics.median_loc}`;
  els.kpiComp.textContent = `${metrics.median_complexity}`;
  ast3d.setCorpus(manifold);

  new Chart(document.getElementById('impChart'), {
    type: 'bar',
    data: {
      labels: (metrics.top_imports || []).map((x) => x.name),
      datasets: [{
        data: (metrics.top_imports || []).map((x) => x.count),
        backgroundColor: '#22d3ee',
        borderRadius: 6,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        y: { beginAtZero: true, ticks: { color: '#94a3b8' }, grid: { color: 'rgba(148,163,184,0.1)' } },
        x: { ticks: { color: '#94a3b8' }, grid: { display: false } },
      },
    },
  });

  renderGit(gitInfo);
  bindEvents();
  await Promise.all([runSearch(), runAst()]);
}

function renderGit(info) {
  const rows = [
    ...(info.commits || []).map((c) => `<div class="git-row"><strong style="color:var(--cyan)">${esc(c.hash)}</strong> ${esc(c.message)}</div>`),
    ...(info.python_files || []).map((f) => `<div class="git-row" style="color:var(--emerald)">py · ${esc(f)}</div>`),
  ];
  els.gitList.innerHTML = rows.join('') || '<div class="git-row">No git history yet.</div>';
}

async function runSearch() {
  const query = els.queryInput.value.trim();
  if (!query) return;
  const res = await fetch('/api/code/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, top_k: 5 }),
  }).then((r) => r.json());

  const hits = res.results || [];
  els.codeResults.innerHTML = hits.map((h, i) => `
    <article class="code-card" data-idx="${i}">
      <div class="code-meta">
        <span>score ${h.score.toFixed(3)} · LOC ${h.loc} · comp ${h.complexity}</span>
        <span>${h.syntax_valid ? 'AST OK' : 'SYNTAX ERR'}</span>
      </div>
      <div style="font-weight:600;font-size:13px">${esc(h.instruction)}</div>
      <pre class="code-pre">${esc(h.code)}</pre>
    </article>
  `).join('');

  els.codeResults.querySelectorAll('.code-card').forEach((card) => {
    card.addEventListener('click', () => {
      const hit = hits[Number(card.dataset.idx)];
      els.codeEditor.value = hit.code;
      runAst();
    });
  });
}

async function runAst() {
  const code = els.codeEditor.value;
  const res = await fetch('/api/ast/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ code }),
  }).then((r) => r.json());

  els.astStats.innerHTML = `
    <div class="ast-pill">LOC: <strong>${res.loc}</strong></div>
    <div class="ast-pill">Complexity: <strong>${res.complexity}</strong></div>
    <div class="ast-pill">Depth: <strong>${res.max_depth}</strong></div>
  `;

  els.warnList.innerHTML = (res.warnings || []).map((w) => `<div class="warn-item">${esc(w)}</div>`).join('')
    || '<div class="ast-pill" style="color:var(--emerald)">0 anti-patterns detected</div>';

  ast3d.renderAst(res);
}

function bindEvents() {
  els.searchForm.addEventListener('submit', (e) => { e.preventDefault(); runSearch(); });
  els.analyzeBtn.addEventListener('click', runAst);

  els.modeAstBtn.addEventListener('click', () => {
    els.modeAstBtn.classList.add('btn-primary');
    els.modeCorpusBtn.classList.remove('btn-primary');
    els.threeSub.textContent = '3D AST tree of the active Python snippet';
    ast3d.setMode('ast');
  });

  els.modeCorpusBtn.addEventListener('click', () => {
    els.modeCorpusBtn.classList.add('btn-primary');
    els.modeAstBtn.classList.remove('btn-primary');
    els.threeSub.textContent = '3D Codebase Complexity Manifold (LOC × Complexity × Semantic SVD1)';
    ast3d.setMode('corpus');
  });

  els.themeBtn.addEventListener('click', () => {
    const cur = document.documentElement.getAttribute('data-theme');
    document.documentElement.setAttribute('data-theme', cur === 'dark' ? 'light' : 'dark');
  });
}

init();
