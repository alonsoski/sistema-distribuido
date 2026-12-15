const NODE_POSITIONS = {
  5: { x: 320, y: 82 },
  4: { x: 138, y: 178 },
  1: { x: 502, y: 178 },
  3: { x: 185, y: 332 },
  2: { x: 455, y: 332 }
};

const TOTAL_NODES = 5;
const CHANNEL_DELAY_MS = 1.0;

let estado = {
  time_ms: 0,
  nodos: {},
  lider: null,
  eleccion_en_curso: false,
  pausado: false,
  velocidad: 1,
  finalizado: false
};
let logs = [];
let selectedNodeId = 5;
let activeFilter = "Todos";
let isCollapsed = false;
let highlights = {};
let ws = null;

function conectar() {
  const protocolo = location.protocol === "https:" ? "wss:" : "ws:";
  ws = new WebSocket(`${protocolo}//${location.host}/ws`);
  ws.addEventListener("message", evento => {
    try {
      manejarMensaje(JSON.parse(evento.data));
    } catch (error) {
      console.error(error);
    }
  });
  ws.addEventListener("close", () => setTimeout(conectar, 1000));
  ws.addEventListener("error", () => {});
}

function enviarComando(comando) {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify(comando));
  }
}

function manejarMensaje(msg) {
  if (msg.tipo === "inicial") {
    estado = msg.estado;
    logs = (msg.historial || []).slice().reverse();
    highlights = {};
    renderAll();
  } else if (msg.tipo === "estado") {
    estado = msg.estado;
    renderAll();
  } else if (msg.tipo === "log") {
    logs.unshift(msg);
    if (logs.length > 300) logs.pop();
    renderConsole();
  } else if (msg.tipo === "mensaje") {
    animarMensaje(msg);
  } else if (msg.tipo === "reinicio") {
    estado = msg.estado;
    logs = [];
    highlights = {};
    renderAll();
  }
}

function animarMensaje(msg) {
  const clases = {
    ELECCION: "active-eleccion",
    OK: "active-ok",
    LIDER: "active-lider",
    LATIDO: "active-latido"
  };
  const a = Math.min(msg.from, msg.to);
  const b = Math.max(msg.from, msg.to);
  const clave = `${a}-${b}`;
  highlights[clave] = {
    cls: clases[msg.mensaje] || "active-latido",
    expiresAt: Date.now() + 650
  };
  renderMesh();
  setTimeout(() => {
    const actual = highlights[clave];
    if (actual && actual.expiresAt <= Date.now()) {
      delete highlights[clave];
      renderMesh();
    }
  }, 700);
}

function formatearTiempo(ms) {
  return `[t=${Number(ms).toFixed(2).padStart(7, "0")} ms]`;
}

function getNode(id) {
  return estado.nodos ? estado.nodos[String(id)] : null;
}

function renderTopBar() {
  const simStateEl = document.getElementById("simStateText");
  if (estado.finalizado) {
    simStateEl.textContent = "Finalizada";
    simStateEl.className = "metric-value paused";
  } else if (estado.pausado) {
    simStateEl.textContent = "Pausada";
    simStateEl.className = "metric-value paused";
  } else {
    simStateEl.textContent = "En ejecución";
    simStateEl.className = "metric-value running";
  }

  document.getElementById("knownLeaderText").textContent =
    estado.lider ? `nodo${estado.lider}` : "Ninguno";
  document.getElementById("electionInProgressText").textContent =
    estado.eleccion_en_curso ? "Sí" : "No";

  const nodos = Object.values(estado.nodos || {});
  const vivos = nodos.filter(n => n.activo).length;
  document.getElementById("activeChannelsText").textContent =
    `${vivos * (vivos - 1)}/20`;
  document.getElementById("simTimeText").textContent =
    `${Number(estado.time_ms || 0).toFixed(2)} ms`;

  document.getElementById("pauseIcon").textContent = estado.pausado ? "▶" : "⏸";
  document.getElementById("pauseLabel").textContent = estado.pausado
    ? "Reanudar"
    : "Pausar";

  document.querySelectorAll(".speed-btn").forEach(btn => {
    btn.classList.toggle(
      "active",
      Number(btn.dataset.speed) === Number(estado.velocidad)
    );
  });
}

function renderMesh() {
  const svg = document.getElementById("meshSvg");
  const nodesLayer = document.getElementById("nodesLayer");
  const ahora = Date.now();

  let linesHtml = "";
  for (let i = 1; i <= TOTAL_NODES; i++) {
    for (let j = i + 1; j <= TOTAL_NODES; j++) {
      const p1 = NODE_POSITIONS[i];
      const p2 = NODE_POSITIONS[j];
      const ni = getNode(i);
      const nj = getNode(j);
      const bothAlive = ni && nj && ni.activo && nj.activo;
      const clave = `${i}-${j}`;
      const hl = highlights[clave];

      let cls = "mesh-link";
      if (!bothAlive) cls += " disabled-link";
      if (hl && hl.expiresAt > ahora) {
        cls += ` ${hl.cls}`;
      } else if (hl) {
        delete highlights[clave];
      }

      linesHtml += `<line x1="${p1.x}" y1="${p1.y}" x2="${p2.x}" y2="${p2.y}" class="${cls}" />`;
    }
  }
  svg.innerHTML = linesHtml;

  let cardsHtml = "";
  for (let id = 1; id <= TOTAL_NODES; id++) {
    const node = getNode(id);
    if (!node) continue;
    const pos = NODE_POSITIONS[id];
    const isLeader = node.activo && node.es_lider;
    const isSelected = id === selectedNodeId;

    let cardCls = "node-card";
    if (!node.activo) cardCls += " dead";
    if (isLeader) cardCls += " leader";
    if (isSelected) cardCls += " selected";

    let badgeHtml = `<span class="tag-active">● Activo</span>`;
    if (!node.activo) {
      badgeHtml = `<span class="tag-dead">Caído</span>`;
    } else if (isLeader) {
      badgeHtml = `<span class="tag-leader">♛ Líder</span>`;
    }

    const actionBtnHtml = node.activo
      ? `<button class="btn-danger-soft" data-fault-id="${id}" data-fault-action="caer" type="button">⏻ Caer</button>`
      : `<button class="btn-revive" data-fault-id="${id}" data-fault-action="recuperar" type="button">↺ Levantar</button>`;

    const leaderText = node.lider ? `nodo${node.lider}` : "—";

    cardsHtml += `
      <div class="${cardCls}" data-node-id="${id}" style="left: ${(pos.x / 640) * 100}%; top: ${(pos.y / 410) * 100}%;">
        <div class="node-top">
          <span class="node-name-wrap">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="3" y="4" width="18" height="12" rx="2"></rect>
              <line x1="8" y1="20" x2="16" y2="20"></line>
              <line x1="12" y1="16" x2="12" y2="20"></line>
            </svg>
            ${node.name}
          </span>
          ${badgeHtml}
        </div>
        <div class="node-sub">
          <span>ID ${node.id}</span>
          <span>L:${leaderText}</span>
        </div>
        ${actionBtnHtml}
      </div>
    `;
  }
  nodesLayer.innerHTML = cardsHtml;

  nodesLayer.querySelectorAll(".node-card").forEach(card => {
    card.addEventListener("click", e => {
      if (e.target.closest("[data-fault-id]")) return;
      selectedNodeId = Number(card.dataset.nodeId);
      renderAll();
    });
  });

  nodesLayer.querySelectorAll("[data-fault-id]").forEach(btn => {
    btn.addEventListener("click", e => {
      e.stopPropagation();
      selectedNodeId = Number(btn.dataset.faultId);
      enviarComando({
        accion: btn.dataset.faultAction,
        nodo: Number(btn.dataset.faultId)
      });
    });
  });
}

function renderInspector() {
  const node = getNode(selectedNodeId) || Object.values(estado.nodos || {})[0];
  if (!node) return;

  const isLeader = node.activo && node.es_lider;

  document.getElementById("inspName").textContent = node.name;
  document.getElementById("inspId").textContent = `ID Bully: ${node.id}`;

  const roleBadge = document.getElementById("inspectorRoleBadge");
  const stateVal = document.getElementById("inspState");

  if (!node.activo) {
    roleBadge.className = "tag-dead";
    roleBadge.textContent = "Caído";
    stateVal.className = "inspector-state-val dead-state";
    stateVal.textContent = "Caído";
  } else if (isLeader) {
    roleBadge.className = "tag-leader";
    roleBadge.textContent = "Líder";
    stateVal.className = "inspector-state-val";
    stateVal.textContent = "Líder";
  } else {
    roleBadge.className = "tag-active";
    roleBadge.textContent = "Activo";
    stateVal.className = "inspector-state-val active-state";
    stateVal.textContent = "Activo";
  }

  document.getElementById("inspKnownLeader").textContent = node.lider
    ? `nodo${node.lider}`
    : "—";

  const activePeers = Object.values(estado.nodos).filter(
    n => n.activo && n.id !== node.id
  ).length;
  const txActive = node.activo ? activePeers : 0;
  const rxActive = node.activo ? activePeers : 0;
  document.getElementById("inspTxRx").textContent =
    `${txActive + rxActive} / 8`;
  document.getElementById("inspElection").textContent = node.en_eleccion
    ? "Sí"
    : "No";

  const faultBtn = document.getElementById("inspFaultBtn");
  faultBtn.style.width = "100%";
  faultBtn.style.justifyContent = "center";
  if (node.activo) {
    faultBtn.className = "btn btn-danger-solid";
    faultBtn.textContent = "⏻ Simular caída";
  } else {
    faultBtn.className = "btn btn-primary";
    faultBtn.textContent = "↺ Simular recuperación";
  }

  const peers = Object.values(estado.nodos).filter(n => n.id !== node.id);
  const tbody = document.getElementById("inspChannelsBody");
  tbody.innerHTML = peers
    .map(peer => {
      const linkOk = node.activo && peer.activo;
      return `
        <tr>
          <td>${node.name} ⇄ ${peer.name}</td>
          <td>${CHANNEL_DELAY_MS.toFixed(1)} ms</td>
          <td class="${linkOk ? "status-ok-text" : "status-down-text"}">
            ${linkOk ? "2 canales OK" : "Canal inactivo"}
          </td>
        </tr>
      `;
    })
    .join("");
}

function renderConsole() {
  const filtered =
    activeFilter === "Todos"
      ? logs
      : logs.filter(entry => entry.categoria === activeFilter);

  document.getElementById("eventCountBadge").textContent = filtered.length;

  const body = document.getElementById("consoleBody");
  if (filtered.length === 0) {
    body.innerHTML =
      '<div class="log-line"><span class="log-msg">Sin eventos para este filtro.</span></div>';
    return;
  }

  body.innerHTML = filtered
    .map(
      entry => `
        <div class="log-line">
          <span class="log-time">${formatearTiempo(entry.time_ms)}</span>
          <span class="log-tag tag-${entry.categoria}">${entry.categoria}</span>
          <span class="log-msg"><strong>${entry.node}</strong>: ${entry.mensaje}</span>
        </div>
      `
    )
    .join("");
}

function renderAll() {
  renderTopBar();
  renderMesh();
  renderInspector();
  renderConsole();
}

document.getElementById("togglePauseBtn").addEventListener("click", () => {
  enviarComando({ accion: estado.pausado ? "reanudar" : "pausar" });
});

document.querySelectorAll(".speed-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    enviarComando({ accion: "velocidad", valor: Number(btn.dataset.speed) });
  });
});

document.getElementById("resetBtn").addEventListener("click", () => {
  enviarComando({ accion: "reiniciar" });
});

document.getElementById("inspFaultBtn").addEventListener("click", () => {
  const node = getNode(selectedNodeId);
  if (!node) return;
  enviarComando({
    accion: node.activo ? "caer" : "recuperar",
    nodo: node.id
  });
});

document.querySelectorAll(".filter-chip").forEach(chip => {
  chip.addEventListener("click", () => {
    document.querySelectorAll(".filter-chip").forEach(c => c.classList.remove("active"));
    chip.classList.add("active");
    activeFilter = chip.dataset.filter;
    renderConsole();
  });
});

document.getElementById("clearLogsBtn").addEventListener("click", () => {
  logs = [];
  renderConsole();
});

document.getElementById("collapseLogsBtn").addEventListener("click", e => {
  isCollapsed = !isCollapsed;
  const body = document.getElementById("consoleBody");
  body.classList.toggle("collapsed", isCollapsed);
  e.currentTarget.textContent = isCollapsed ? "Expandir ▸" : "Contraer ▾";
});

renderAll();
conectar();
