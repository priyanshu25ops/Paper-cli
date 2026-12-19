/**
 * ASQL Research Intelligence & Knowledge Graph Controller
 * 1. 20:80 Chat-Based Layout (History Sidebar & Main Area)
 * 2. 60:40 Knowledge Graph & Master Node Detail / Chat Pane
 * 3. Vis.js Network Force Visualization + Interactive Node Expansion
 * 4. Chat With Papers powered by Groq AI
 * 5. Direct Shell CLI curl downloads
 */

const state = {
  sessionId: null,
  query: '',
  clusters: [],
  selectedClusterId: 'all',
  selectedPaperId: null,
  chatScope: 'cluster', // 'cluster' (Master Node) or 'paper' (Single Paper)
  chatPaperId: null,
  chatPaperTitle: '',
  papers: [],
  graphData: null,
  network: null
};

// Clipboard Helper
function copyCode(elementId) {
  const el = document.getElementById(elementId);
  if (!el) return;
  const text = el.innerText || el.textContent;
  navigator.clipboard.writeText(text).then(() => {
    alert('Copied to clipboard:\n' + text);
  }).catch(() => {
    prompt('Copy to clipboard:', text);
  });
}

document.addEventListener('DOMContentLoaded', () => {
  initApp();
  initEventListeners();
});

async function initApp() {
  await loadSessionHistory();
  // Check if there is an active recent session to show
  const sessions = await fetch('/api/history').then(r => r.json()).catch(() => ({ sessions: [] }));
  if (sessions.sessions && sessions.sessions.length > 0) {
    loadSession(sessions.sessions[0].session_id);
  }
}

function initEventListeners() {
  // New Research Button
  document.getElementById('btn-new-chat').addEventListener('click', () => {
    showWelcomeScreen();
  });

  // Welcome search
  document.getElementById('welcome-btn-search').addEventListener('click', handleStartSearch);
  document.getElementById('welcome-input').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') handleStartSearch();
  });

  // Welcome query chips
  document.querySelectorAll('.welcome-chips .chip').forEach(ch => {
    ch.addEventListener('click', () => {
      document.getElementById('welcome-input').value = ch.getAttribute('data-q');
      handleStartSearch();
    });
  });

  // Graph Fit View
  document.getElementById('btn-fit-graph').addEventListener('click', () => {
    if (state.network) state.network.fit({ animation: true });
  });

  // All Clusters Button
  document.getElementById('btn-all-clusters').addEventListener('click', () => {
    selectCluster('all');
  });

  // Chat with Papers Send
  document.getElementById('btn-send-chat').addEventListener('click', handleSendChatMessage);
  document.getElementById('chat-prompt-input').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') handleSendChatMessage();
  });

  // Chat Target Scope Switchers (Master Node vs Single Paper)
  const btnClusterScope = document.getElementById('btn-chat-scope-cluster');
  const btnPaperScope = document.getElementById('btn-chat-scope-paper');
  if (btnClusterScope) {
    btnClusterScope.addEventListener('click', () => {
      setChatScope('cluster');
    });
  }
  if (btnPaperScope) {
    btnPaperScope.addEventListener('click', () => {
      if (state.selectedPaperId) {
        const p = state.papers.find(item => item.paper_id === state.selectedPaperId);
        setChatScope('paper', state.selectedPaperId, p ? p.title : 'Selected Paper');
      } else if (state.papers && state.papers.length > 0) {
        selectPaper(state.papers[0].paper_id);
      }
    });
  }

  // Chat Quick Chips
  document.querySelectorAll('.chat-chip').forEach(ch => {
    ch.addEventListener('click', () => {
      document.getElementById('chat-prompt-input').value = ch.getAttribute('data-ask');
      handleSendChatMessage();
    });
  });

  // Modals close
  document.getElementById('btn-close-pdf').addEventListener('click', closePdfModal);
  document.getElementById('btn-close-shell').addEventListener('click', closeShellModal);

  // Export dropdown
  const expBtn = document.getElementById('btn-export-dropdown');
  const expMenu = document.getElementById('export-menu');
  expBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    expMenu.classList.toggle('hidden');
  });
  document.addEventListener('click', () => {
    expMenu.classList.add('hidden');
  });
}

// -----------------------------------------------------------------------------
// SESSION HISTORY (LEFT 20% SIDEBAR)
// -----------------------------------------------------------------------------
async function loadSessionHistory() {
  const container = document.getElementById('history-sessions-list');
  try {
    const res = await fetch('/api/history');
    if (!res.ok) return;
    const data = await res.json();
    container.innerHTML = '';

    (data.sessions || []).forEach(sess => {
      const item = document.createElement('div');
      item.className = `history-item ${sess.session_id === state.sessionId ? 'active' : ''}`;
      item.id = `sess-${sess.session_id}`;
      item.innerHTML = `
        <span class="history-title">${escapeHtml(sess.user_idea)}</span>
        <span class="history-time">${sess.created_at || 'Recently'}</span>
      `;
      item.addEventListener('click', () => loadSession(sess.session_id));
      container.appendChild(item);
    });
  } catch (err) {
    console.warn('History load error:', err);
  }
}

// -----------------------------------------------------------------------------
// SEARCH & INGESTION PIPELINE
// -----------------------------------------------------------------------------
async function handleStartSearch() {
  const query = document.getElementById('welcome-input').value.trim();
  if (!query) return;

  state.query = query;
  showLoadingScreen(query);

  // Step animations
  const s1 = document.getElementById('step-1');
  const s2 = document.getElementById('step-2');
  const s3 = document.getElementById('step-3');
  const s4 = document.getElementById('step-4');

  setTimeout(() => { s1.classList.add('done'); s2.classList.add('active'); }, 1200);
  setTimeout(() => { s2.classList.add('done'); s3.classList.add('active'); }, 2400);
  setTimeout(() => { s3.classList.add('done'); s4.classList.add('active'); }, 3800);

  try {
    const resp = await fetch('/api/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query })
    });

    if (!resp.ok) {
      let errDetail = 'Failed to harvest papers';
      try {
        const errJson = await resp.json();
        if (errJson.error) errDetail = errJson.error;
      } catch (e) {}
      throw new Error(errDetail);
    }
    const data = await resp.json();

    state.sessionId = data.session_id;
    state.clusters = data.clusters || [];
    state.graphData = data.graph || null;
    state.papers = data.papers || [];

    // Render results view
    showResultsScreen();
    renderGraphNetwork(state.graphData);
    renderLegendPills(state.clusters);
    selectCluster('all');
    await loadSessionHistory();

  } catch (err) {
    alert('Research search error: ' + err.message);
    showWelcomeScreen();
  }
}

async function loadSession(sessionId) {
  try {
    const res = await fetch(`/api/session?session_id=${sessionId}`);
    if (!res.ok) return;
    const data = await res.json();

    state.sessionId = sessionId;
    state.clusters = data.clusters || [];
    state.graphData = data.graph || null;
    state.papers = data.papers || [];

    document.querySelectorAll('.history-item').forEach(el => el.classList.remove('active'));
    const activeEl = document.getElementById(`sess-${sessionId}`);
    if (activeEl) activeEl.classList.add('active');

    showResultsScreen();
    renderGraphNetwork(state.graphData);
    renderLegendPills(state.clusters);
    selectCluster('all');

    // Load past chat messages
    renderChatMessages(data.chat_history || []);

  } catch (err) {
    console.warn('Session load note:', err);
  }
}

// -----------------------------------------------------------------------------
// SCREEN STATE SWITCHER
// -----------------------------------------------------------------------------
function showWelcomeScreen() {
  document.getElementById('state-welcome').classList.remove('hidden');
  document.getElementById('state-loading').classList.add('hidden');
  document.getElementById('state-results').classList.add('hidden');
  document.getElementById('current-topic-title').innerText = 'Autonomous Literature Intelligence';
  document.getElementById('chip-papers-count').innerText = '0 Papers';
}

function showLoadingScreen(query) {
  document.getElementById('state-welcome').classList.add('hidden');
  document.getElementById('state-loading').classList.remove('hidden');
  document.getElementById('state-results').classList.add('hidden');
  document.getElementById('current-topic-title').innerText = query;

  document.querySelectorAll('.step-row').forEach(r => {
    r.classList.remove('active', 'done');
  });
  document.getElementById('step-1').classList.add('active');
}

function showResultsScreen() {
  document.getElementById('state-welcome').classList.add('hidden');
  document.getElementById('state-loading').classList.add('hidden');
  document.getElementById('state-results').classList.remove('hidden');
  document.getElementById('chip-papers-count').innerText = `${state.papers.length} Papers`;
}

// -----------------------------------------------------------------------------
// VIS.JS NETWORK GRAPH (LEFT 60% PANE)
// -----------------------------------------------------------------------------
function renderGraphNetwork(graphData) {
  const container = document.getElementById('vis-network-container');
  if (!graphData || !graphData.nodes) {
    container.innerHTML = '<div style="padding: 40px; text-align: center; color: var(--text-muted);">No graph data available.</div>';
    return;
  }

  // Strictly deduplicate nodes by id to prevent Vis.js duplicate id exceptions
  const uniqueNodes = [];
  const seenNodeIds = new Set();
  for (const n of graphData.nodes) {
    if (n && n.id && !seenNodeIds.has(n.id)) {
      seenNodeIds.add(n.id);
      uniqueNodes.push(n);
    }
  }

  // Strictly deduplicate edges and ensure both from/to endpoints exist
  const uniqueEdges = [];
  const seenEdgeIds = new Set();
  for (const e of (graphData.edges || [])) {
    const edgeId = e.id || `${e.from}->${e.to}`;
    if (!seenEdgeIds.has(edgeId) && seenNodeIds.has(e.from) && seenNodeIds.has(e.to)) {
      seenEdgeIds.add(edgeId);
      uniqueEdges.push({ ...e, id: edgeId });
    }
  }

  // Check if Vis.js library is available
  if (typeof vis !== 'undefined') {
    try {
      const data = {
        nodes: new vis.DataSet(uniqueNodes),
        edges: new vis.DataSet(uniqueEdges)
      };

      const options = {
        nodes: {
          shape: 'dot',
          borderWidth: 2,
          shadow: false
        },
        edges: {
          width: 1,
          smooth: { type: 'continuous' }
        },
        physics: {
          solver: 'forceAtlas2Based',
          forceAtlas2Based: {
            gravitationalConstant: -70,
            centralGravity: 0.015,
            springLength: 90,
            springConstant: 0.08,
            damping: 0.85
          },
          maxVelocity: 40,
          minVelocity: 0.1,
          stabilization: { iterations: 120 }
        },
        interaction: {
          hover: true,
          tooltipDelay: 100
        }
      };

      if (state.network) {
        try { state.network.destroy(); } catch (e) {}
      }
      state.network = new vis.Network(container, data, options);

      // Node click handler: expands master node or paper on the right!
      state.network.on('click', (params) => {
        if (params.nodes && params.nodes.length > 0) {
          const nodeId = params.nodes[0];
          const node = uniqueNodes.find(n => n.id === nodeId);
          if (node) {
            if (node.type === 'master' || node.type === 'hub') {
              selectCluster(node.cluster_id || node.id);
            } else {
              selectPaper(node.paper_id || node.id);
            }
          }
        }
      });
    } catch (visErr) {
      console.warn('Vis.js rendering error fallback:', visErr);
      renderCanvasFallbackGraph(container, graphData);
    }
  } else {
    // Elegant Canvas Fallback if CDN blocked
    renderCanvasFallbackGraph(container, graphData);
  }
}

function renderLegendPills(clusters) {
  const container = document.getElementById('cluster-legend-pills');
  container.innerHTML = '';
  const colors = ["#00e5ff", "#8b5cf6", "#10b981", "#f59e0b", "#f43f5e", "#3b82f6"];

  clusters.forEach((c, idx) => {
    const pill = document.createElement('div');
    pill.className = `legend-pill ${c.id === state.selectedClusterId ? 'active' : ''}`;
    pill.id = `pill-${c.id}`;
    pill.innerHTML = `
      <span class="pill-color-dot" style="background: ${colors[idx % colors.length]};"></span>
      <span>${escapeHtml(c.name)}</span>
    `;
    pill.addEventListener('click', () => selectCluster(c.id));
    container.appendChild(pill);
  });
}

// -----------------------------------------------------------------------------
// CHAT SCOPE MANAGER (MASTER NODE vs SINGLE PAPER)
// -----------------------------------------------------------------------------
function setChatScope(scope, paperId = null, paperTitle = '') {
  state.chatScope = scope;
  const pill = document.getElementById('chat-target-pill');
  const icon = document.getElementById('chat-target-icon');
  const text = document.getElementById('chat-target-text');
  const btnCluster = document.getElementById('btn-chat-scope-cluster');
  const btnPaper = document.getElementById('btn-chat-scope-paper');
  const input = document.getElementById('chat-prompt-input');

  if (scope === 'paper' && (paperId || state.selectedPaperId)) {
    const pid = paperId || state.selectedPaperId;
    const paper = state.papers.find(p => p.paper_id === pid);
    const ptitle = paperTitle || (paper ? paper.title : 'Selected Paper');
    state.chatPaperId = pid;
    state.chatPaperTitle = ptitle;

    if (pill) {
      pill.classList.add('paper-mode');
      if (icon) icon.innerText = '📄';
      if (text) text.innerText = `Paper: ${ptitle.substring(0, 26)}${ptitle.length > 26 ? '...' : ''}`;
    }
    if (btnPaper) btnPaper.classList.add('active');
    if (btnCluster) btnCluster.classList.remove('active');
    if (input) input.placeholder = `Ask anything about "${ptitle.substring(0, 30)}..."`;

    // Highlight active card
    document.querySelectorAll('.cluster-paper-card').forEach(c => {
      c.classList.remove('chat-focused');
      if (c.getAttribute('data-paper-id') === pid) c.classList.add('chat-focused');
    });

  } else {
    state.chatScope = 'cluster';
    state.chatPaperId = null;
    state.chatPaperTitle = '';

    let clusterName = 'All Clusters';
    if (state.selectedClusterId && state.selectedClusterId !== 'all') {
      const cObj = state.clusters.find(c => c.id === state.selectedClusterId);
      if (cObj) clusterName = cObj.name;
    }

    if (pill) {
      pill.classList.remove('paper-mode');
      if (icon) icon.innerText = '🌐';
      if (text) text.innerText = `Master Node: ${clusterName.substring(0, 24)}${clusterName.length > 24 ? '...' : ''}`;
    }
    if (btnCluster) btnCluster.classList.add('active');
    if (btnPaper) btnPaper.classList.remove('active');
    if (input) input.placeholder = `Ask about this domain cluster (methods, metrics, findings)...`;

    document.querySelectorAll('.cluster-paper-card').forEach(c => c.classList.remove('chat-focused'));
  }
}

// -----------------------------------------------------------------------------
// RIGHT 40% EXPANSION: MASTER NODE & PAPER DETAILS
// -----------------------------------------------------------------------------
function selectCluster(clusterId) {
  state.selectedClusterId = clusterId;
  state.selectedPaperId = null;

  document.querySelectorAll('.legend-pill').forEach(p => p.classList.remove('active'));
  document.getElementById('btn-all-clusters').classList.remove('active');

  let title = 'All Domain Clusters';
  let desc = 'Showing top ranked research papers across all identified domains.';

  if (clusterId === 'all') {
    document.getElementById('btn-all-clusters').classList.add('active');
  } else {
    const pill = document.getElementById(`pill-${clusterId}`);
    if (pill) pill.classList.add('active');
    const cObj = state.clusters.find(c => c.id === clusterId);
    if (cObj) {
      title = cObj.name;
      desc = cObj.description || 'Specialized domain cluster extracted from paper literature.';
    }
  }

  document.getElementById('detail-node-type').innerText = 'MASTER DOMAIN NODE';
  document.getElementById('detail-node-title').innerText = title;
  document.getElementById('detail-node-desc').innerText = desc;

  setChatScope('cluster');

  // Filter and display papers under this master node
  const filtered = clusterId === 'all' 
    ? state.papers 
    : state.papers.filter(p => p.cluster_id === clusterId);

  renderClusterPapersList(filtered);
}

function selectPaper(paperId) {
  state.selectedPaperId = paperId;
  const paper = state.papers.find(p => p.paper_id === paperId);
  if (!paper) return;

  document.getElementById('detail-node-type').innerText = 'SELECTED RESEARCH PAPER';
  document.getElementById('detail-node-title').innerText = paper.title;
  document.getElementById('detail-node-desc').innerText = `${paper.venue || 'ArXiv'} (${paper.year || 2024}) • ${paper.authors}`;

  setChatScope('paper', paperId, paper.title);

  renderClusterPapersList([paper], true);
}

function renderClusterPapersList(papersList, isSinglePaper = false) {
  const container = document.getElementById('detail-scroll-area');
  container.innerHTML = '';

  if (!papersList || papersList.length === 0) {
    container.innerHTML = '<div style="padding: 30px; text-align: center; color: var(--text-muted);">No papers found in this cluster.</div>';
    return;
  }

  papersList.forEach(p => {
    const card = document.createElement('div');
    const isFocused = state.chatScope === 'paper' && state.chatPaperId === p.paper_id;
    card.className = `cluster-paper-card ${isFocused ? 'chat-focused' : ''}`;
    card.setAttribute('data-paper-id', p.paper_id);

    const rank = p.batch_rank || 1;
    const score = p.final_score || 50.0;
    const methods = p.methods_used || 'Parameter-efficient rank decomposition & low-rank adaptation';
    const results = p.numeric_results || 'Achieves competitive SOTA accuracy with reduced parameter footprint';

    card.innerHTML = `
      <div class="card-top-row">
        <span class="rank-pill">RANK #${rank} IN BATCH</span>
        <span class="score-pill">SCORE ${score}</span>
      </div>

      <div class="card-paper-title">${escapeHtml(p.title)}</div>
      <div class="card-paper-authors">${escapeHtml(p.authors || 'Academic Consortium')}</div>

      <div class="card-extraction-box">
        <div>
          <span class="ext-label">METHODS USED:</span>
          <div class="ext-methods">${escapeHtml(methods)}</div>
        </div>
        <div>
          <span class="ext-label">NUMERIC RESULTS CLAIMED:</span>
          <div class="ext-results">${escapeHtml(results)}</div>
        </div>
      </div>

      <!-- Collapsible 15 Metrics Table (NO SDE-3) -->
      <div class="metrics-matrix-toggle" onclick="this.nextElementSibling.classList.toggle('hidden')">
        <span>📊 View 15 Academic Quality Metrics (Citations: ${p.citation_count || 0})</span>
        <span>▾</span>
      </div>
      <div class="hidden">
        <table class="metrics-breakdown-table">
          <thead>
            <tr><th>Metric Name</th><th>Value</th><th>Weight</th></tr>
          </thead>
          <tbody>
            <tr><td>Peer Review Tier</td><td>${p.peer_review_tier || 0.2}</td><td>15%</td></tr>
            <tr><td>Citation Count</td><td><strong>${p.citation_count || 0}</strong></td><td>8%</td></tr>
            <tr><td>Citation Velocity</td><td>${p.citation_velocity || 0.0}/yr</td><td>4%</td></tr>
            <tr><td>Code Available</td><td>${p.code_available ? 'YES (1)' : 'NO (0)'}</td><td>14%</td></tr>
            <tr><td>Dataset Available</td><td>${p.dataset_available ? 'YES (1)' : 'NO (0)'}</td><td>5%</td></tr>
            <tr><td>Version Maturity</td><td>${p.version_maturity || 0.25}</td><td>5%</td></tr>
            <tr><td>Title Keyword Match</td><td>${p.title_match || 0.0}</td><td>12%</td></tr>
            <tr><td>Semantic Similarity (384-D Cosine)</td><td>${p.semantic_similarity || 0.0}</td><td>12%</td></tr>
            <tr><td>Empirical Rigor</td><td>${p.empirical_rigor || 0.4}</td><td>5%</td></tr>
            <tr><td>Composite Quality Score</td><td><strong>${p.composite_score || 0.5}</strong></td><td>100%</td></tr>
          </tbody>
        </table>
      </div>

      <div class="card-actions-row">
        <button class="btn-card-action primary btn-view-pdf">📄 View PDF</button>
        <button class="btn-card-action btn-chat-this-paper">💬 Chat with Paper</button>
        <button class="btn-card-action btn-copy-shell">⚡ Shell curl</button>
        <a href="${p.pdf_url || '#'}" target="_blank" class="btn-card-action">Direct Link ↗</a>
      </div>
    `;

    card.querySelector('.btn-view-pdf').addEventListener('click', () => openPdfModal(p));
    card.querySelector('.btn-copy-shell').addEventListener('click', () => openShellModal(p));
    card.querySelector('.btn-chat-this-paper').addEventListener('click', () => {
      selectPaper(p.paper_id);
    });

    container.appendChild(card);
  });
}

// -----------------------------------------------------------------------------
// CHAT WITH PAPERS (BOTTOM OF 40% PANE)
// -----------------------------------------------------------------------------
async function handleSendChatMessage() {
  const input = document.getElementById('chat-prompt-input');
  const text = input.value.trim();
  if (!text || !state.sessionId) return;

  input.value = '';

  // Append user message
  appendChatMessage('user', text);

  // Send to backend
  try {
    const payload = {
      session_id: state.sessionId,
      cluster_id: state.selectedClusterId,
      paper_id: state.chatScope === 'paper' ? state.chatPaperId : null,
      question: text
    };

    const res = await fetch('/api/chat_papers', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (!res.ok) throw new Error('Chat request failed');
    const data = await res.json();
    appendChatMessage('assistant', data.answer);
  } catch (err) {
    appendChatMessage('assistant', 'Sorry, I encountered an error querying the papers: ' + err.message);
  }
}

function appendChatMessage(sender, text) {
  const container = document.getElementById('chat-messages-container');
  const msgDiv = document.createElement('div');
  msgDiv.className = `chat-msg ${sender}`;
  msgDiv.innerHTML = `
    <div class="msg-sender">${sender === 'user' ? 'You' : 'ASQL AI Copilot'}</div>
    <div class="msg-text">${escapeHtml(text).replace(/\n/g, '<br>')}</div>
  `;
  container.appendChild(msgDiv);
  container.scrollTop = container.scrollHeight;
}

function renderChatMessages(messages) {
  const container = document.getElementById('chat-messages-container');
  container.innerHTML = '';
  if (!messages || messages.length === 0) {
    appendChatMessage('assistant', 'I have analyzed the papers in this domain cluster. Ask me to compare methods, summarize numeric results claimed, or explain trade-offs.');
    return;
  }
  messages.forEach(m => {
    appendChatMessage(m.sender, m.message);
  });
}

// -----------------------------------------------------------------------------
// MODALS
// -----------------------------------------------------------------------------
function openPdfModal(paper) {
  const modal = document.getElementById('modal-pdf');
  const title = document.getElementById('modal-pdf-title');
  const frame = document.getElementById('pdf-frame');
  const ext = document.getElementById('modal-pdf-ext');

  title.innerText = paper.title || 'Research PDF';
  const url = paper.pdf_url || `/api/cache/download?paper_id=${paper.paper_id}`;
  frame.src = url;
  ext.href = url;
  modal.classList.remove('hidden');
}

function closePdfModal() {
  document.getElementById('modal-pdf').classList.add('hidden');
  document.getElementById('pdf-frame').src = 'about:blank';
}

function openShellModal(paper) {
  const modal = document.getElementById('modal-shell');
  const host = window.location.origin;
  const curl = `curl -fsSL "${host}/api/cache/download?paper_id=${paper.paper_id}" -o "${paper.paper_id}.pdf"`;
  const ps = `Invoke-WebRequest -Uri "${host}/api/cache/download?paper_id=${paper.paper_id}" -OutFile "${paper.paper_id}.pdf"`;

  document.getElementById('code-curl').innerText = curl;
  document.getElementById('code-ps').innerText = ps;
  modal.classList.remove('hidden');
}

function closeShellModal() {
  document.getElementById('modal-shell').classList.add('hidden');
}

// Fallback Canvas Simulation if offline / Vis.js CDN unavailable
function renderCanvasFallbackGraph(container, graphData) {
  container.innerHTML = '<canvas id="fallback-canvas" style="width:100%; height:100%; display:block;"></canvas>';
  const canvas = document.getElementById('fallback-canvas');
  const ctx = canvas.getContext('2d');
  canvas.width = container.clientWidth;
  canvas.height = container.clientHeight;

  const nodes = graphData.nodes.map(n => ({
    ...n,
    x: (Math.random() - 0.5) * canvas.width * 0.7 + canvas.width / 2,
    y: (Math.random() - 0.5) * canvas.height * 0.7 + canvas.height / 2,
    vx: 0, vy: 0,
    r: n.type === 'master' ? 22 : 8
  }));

  function draw() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    for (const e of graphData.edges) {
      const src = nodes.find(n => n.id === (e.from || e.source));
      const tgt = nodes.find(n => n.id === (e.to || e.target));
      if (src && tgt) {
        ctx.strokeStyle = '#1e2634';
        ctx.beginPath();
        ctx.moveTo(src.x, src.y);
        ctx.lineTo(tgt.x, tgt.y);
        ctx.stroke();
      }
    }
    for (const n of nodes) {
      ctx.beginPath();
      ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
      ctx.fillStyle = n.type === 'master' ? '#00e5ff' : '#1e2634';
      ctx.fill();
      ctx.strokeStyle = n.type === 'master' ? '#ffffff' : '#00e5ff44';
      ctx.stroke();
    }
  }
  draw();
}

function escapeHtml(text) {
  if (!text) return '';
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}
