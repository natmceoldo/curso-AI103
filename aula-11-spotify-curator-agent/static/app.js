const state = {
  sessionId: null,
  busy: false,
  spotifyConnected: false,
  tracks: [],
  playlist: null,
};

const els = {
  sidebar: document.getElementById("sidebar"),
  toggleSidebarBtn: document.getElementById("toggle-sidebar-btn"),
  foundryBadge: document.getElementById("foundry-badge"),
  spotifyDot: document.getElementById("spotify-dot"),
  spotifyCardBody: document.getElementById("spotify-card-body"),
  playlistCreatedCard: document.getElementById("playlist-created-card"),
  createdPlaylistName: document.getElementById("created-playlist-name"),
  createdPlaylistMeta: document.getElementById("created-playlist-meta"),
  createdPlaylistLink: document.getElementById("created-playlist-link"),
  tracksCount: document.getElementById("tracks-count"),
  tracksList: document.getElementById("tracks-list"),
  newChatBtn: document.getElementById("new-chat-btn"),
  statusLine: document.getElementById("status-line"),
  messagesContainer: document.getElementById("messages-container"),
  welcomeCard: document.getElementById("welcome-card"),
  approvalBar: document.getElementById("approval-bar"),
  approvePublicBtn: document.getElementById("approve-public-btn"),
  approvePrivateBtn: document.getElementById("approve-private-btn"),
  requestChangesBtn: document.getElementById("request-changes-btn"),
  chatForm: document.getElementById("chat-form"),
  messageInput: document.getElementById("message-input"),
  sendBtn: document.getElementById("send-btn"),
};

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatInlineMarkdown(text) {
  let out = escapeHtml(text);
  out = out.replace(
    /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
    '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>'
  );
  out = out.replace(
    /(^|[\s(])(https?:\/\/[^\s<)]+)/g,
    '$1<a href="$2" target="_blank" rel="noopener noreferrer">$2</a>'
  );
  out = out.replace(/`([^`]+)`/g, "<code>$1</code>");
  out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  out = out.replace(/\*([^*]+)\*/g, "<em>$1</em>");
  return out;
}

function renderMarkdown(md) {
  const lines = String(md || "").split(/\r?\n/);
  const html = [];
  let inUl = false;
  let inOl = false;

  const closeLists = () => {
    if (inUl) {
      html.push("</ul>");
      inUl = false;
    }
    if (inOl) {
      html.push("</ol>");
      inOl = false;
    }
  };

  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed) {
      closeLists();
      continue;
    }

    const headingMatch = trimmed.match(/^(#{1,3})\s+(.+)$/);
    if (headingMatch) {
      closeLists();
      const level = headingMatch[1].length;
      html.push(`<h${level}>${formatInlineMarkdown(headingMatch[2])}</h${level}>`);
      continue;
    }

    const ulMatch = trimmed.match(/^[-*]\s+(.+)$/);
    if (ulMatch) {
      if (inOl) {
        html.push("</ol>");
        inOl = false;
      }
      if (!inUl) {
        html.push("<ul>");
        inUl = true;
      }
      html.push(`<li>${formatInlineMarkdown(ulMatch[1])}</li>`);
      continue;
    }

    const olMatch = trimmed.match(/^\d+\.\s+(.+)$/);
    if (olMatch) {
      if (inUl) {
        html.push("</ul>");
        inUl = false;
      }
      if (!inOl) {
        html.push("<ol>");
        inOl = true;
      }
      html.push(`<li>${formatInlineMarkdown(olMatch[1])}</li>`);
      continue;
    }

    closeLists();
    html.push(`<p>${formatInlineMarkdown(trimmed)}</p>`);
  }

  closeLists();
  return html.join("");
}

function scrollToBottom() {
  els.messagesContainer.scrollTop = els.messagesContainer.scrollHeight;
}

function renderTracks() {
  els.tracksCount.textContent = String(state.tracks.length);

  if (state.tracks.length === 0) {
    els.tracksList.innerHTML = `
      <div class="empty-tracks">
        As músicas reais encontradas pelo agente aparecerão aqui antes da aprovação.
      </div>
    `;
    return;
  }

  els.tracksList.innerHTML = state.tracks
    .map((track) => {
      const cover = track.cover_url
        ? `<img class="track-cover" src="${escapeHtml(track.cover_url)}" alt="" loading="lazy" />`
        : `<div class="track-cover">🎵</div>`;
      const href = track.spotify_url || "#";
      const target = track.spotify_url ? 'target="_blank" rel="noopener noreferrer"' : "";
      const meta = [track.artist, track.year].filter(Boolean).join(" · ");
      return `
        <a class="track-item" href="${escapeHtml(href)}" ${target}>
          ${cover}
          <div class="track-info">
            <div class="track-name">${escapeHtml(track.name)}</div>
            <div class="track-artist">${escapeHtml(meta)}</div>
          </div>
        </a>
      `;
    })
    .join("");
}

function renderCreatedPlaylist() {
  if (!state.playlist) {
    els.playlistCreatedCard.classList.add("hidden");
    return;
  }

  els.createdPlaylistName.textContent = state.playlist.name;
  els.createdPlaylistMeta.textContent = `${state.playlist.track_count} faixas adicionadas`;
  if (state.playlist.url) {
    els.createdPlaylistLink.href = state.playlist.url;
    els.createdPlaylistLink.classList.remove("hidden");
  } else {
    els.createdPlaylistLink.classList.add("hidden");
  }
  els.playlistCreatedCard.classList.remove("hidden");
}

function renderSpotifyCard(spotify) {
  els.spotifyDot.className = "status-dot";
  state.spotifyConnected = Boolean(spotify && spotify.connected);

  if (!spotify || !spotify.configured) {
    els.spotifyDot.classList.add("error");
    els.spotifyCardBody.innerHTML = `
      <p class="muted">${escapeHtml((spotify && spotify.error) || "Credenciais do Spotify não configuradas no .env.")}</p>
    `;
    return;
  }

  if (spotify.connected && spotify.user) {
    els.spotifyDot.classList.add("connected");
    const initials = (spotify.user.display_name || "SP").slice(0, 2).toUpperCase();
    const avatar = spotify.user.image_url
      ? `<img class="spotify-avatar" src="${escapeHtml(spotify.user.image_url)}" alt="" />`
      : `<div class="spotify-avatar">${escapeHtml(initials)}</div>`;

    els.spotifyCardBody.innerHTML = `
      <div class="spotify-user">
        ${avatar}
        <div class="spotify-user-meta">
          <div class="spotify-user-name">${escapeHtml(spotify.user.display_name)}</div>
          <div class="muted">Autenticado</div>
        </div>
      </div>
      <div class="spotify-actions">
        <button class="btn btn-ghost btn-sm" id="disconnect-spotify-btn" type="button">Trocar conta</button>
      </div>
    `;

    document
      .getElementById("disconnect-spotify-btn")
      .addEventListener("click", disconnectSpotify);
    return;
  }

  const authUrl = spotify.authorize_url || "";
  els.spotifyCardBody.innerHTML = `
    <p class="muted">Conecte sua conta para buscar músicas e salvar playlists.</p>
    <div class="spotify-actions">
      <button class="btn btn-primary btn-sm btn-full" id="connect-spotify-btn" type="button">
        Conectar ao Spotify
      </button>
      ${
        authUrl
          ? `<a class="btn btn-secondary btn-sm btn-full" href="${escapeHtml(authUrl)}" target="_blank" rel="noopener noreferrer">Abrir link de autorização</a>`
          : ""
      }
    </div>
    <div class="manual-exchange">
      <label class="muted" for="manual-callback-input">Ou cole a URL após autorizar:</label>
      <input id="manual-callback-input" type="text" placeholder="http://127.0.0.1:8888/callback?code=..." />
      <button class="btn btn-secondary btn-sm" id="exchange-spotify-btn" type="button">Validar código</button>
    </div>
  `;

  document
    .getElementById("connect-spotify-btn")
    .addEventListener("click", connectSpotify);
  document
    .getElementById("exchange-spotify-btn")
    .addEventListener("click", exchangeSpotifyCode);
}

async function fetchStatus() {
  try {
    const res = await fetch("/api/status");
    const data = await res.json();

    if (data.foundry) {
      const modelLabel = data.foundry.model ? `Foundry · ${data.foundry.model}` : "Microsoft Foundry";
      els.foundryBadge.textContent = modelLabel;
      if (!data.foundry.agent_ready && data.foundry.error) {
        els.statusLine.textContent = `Atenção: ${data.foundry.error}`;
      } else {
        els.statusLine.textContent = "Pronto para criar sua playlist personalizada";
      }
    }

    renderSpotifyCard(data.spotify);
  } catch (err) {
    els.statusLine.textContent = "Falha ao verificar status do servidor.";
  }
}

async function connectSpotify() {
  const btn = document.getElementById("connect-spotify-btn");
  if (btn) {
    btn.disabled = true;
    btn.textContent = "Aguardando autorização...";
  }

  try {
    const res = await fetch("/api/spotify/connect", { method: "POST" });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Erro ao iniciar autenticação.");
    }

    // Poll briefly while user finishes OAuth in browser
    let attempts = 0;
    const timer = setInterval(async () => {
      attempts += 1;
      await fetchStatus();
      if (state.spotifyConnected || attempts >= 30) {
        clearInterval(timer);
      }
    }, 2000);
  } catch (err) {
    alert(err.message);
    await fetchStatus();
  }
}

async function exchangeSpotifyCode() {
  const input = document.getElementById("manual-callback-input");
  const value = input ? input.value.trim() : "";
  if (!value) return;

  try {
    const res = await fetch("/api/spotify/exchange", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ callback_url_or_code: value }),
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Erro ao validar código.");
    }
    await fetchStatus();
  } catch (err) {
    alert(err.message);
  }
}

async function disconnectSpotify() {
  await fetch("/api/spotify/disconnect", { method: "POST" });
  await fetchStatus();
}

function appendUserMessage(text) {
  els.welcomeCard.classList.add("hidden");
  const wrapper = document.createElement("div");
  wrapper.className = "msg msg-user";
  wrapper.innerHTML = `
    <div class="msg-role">Você</div>
    <div class="msg-bubble">${escapeHtml(text)}</div>
  `;
  els.messagesContainer.appendChild(wrapper);
  scrollToBottom();
}

function createAssistantTurn() {
  els.welcomeCard.classList.add("hidden");
  const wrapper = document.createElement("div");
  wrapper.className = "msg msg-assistant";

  const roleEl = document.createElement("div");
  roleEl.className = "msg-role";
  roleEl.textContent = "Curador Spotify";

  const toolEl = document.createElement("div");
  toolEl.className = "tool-status";
  toolEl.innerHTML = `<span class="spinner"></span><span class="tool-label">Pensando...</span>`;

  const bubbleEl = document.createElement("div");
  bubbleEl.className = "msg-bubble markdown-body hidden";

  wrapper.appendChild(roleEl);
  wrapper.appendChild(toolEl);
  wrapper.appendChild(bubbleEl);
  els.messagesContainer.appendChild(wrapper);
  scrollToBottom();

  return {
    wrapper,
    toolEl,
    toolLabel: toolEl.querySelector(".tool-label"),
    bubbleEl,
  };
}

function setBusy(busy) {
  state.busy = busy;
  els.sendBtn.disabled = busy;
  els.newChatBtn.disabled = busy;
  els.approvePublicBtn.disabled = busy;
  els.approvePrivateBtn.disabled = busy;
}

async function sendMessage(text) {
  const trimmed = text.trim();
  if (!trimmed || state.busy) return;

  els.approvalBar.classList.add("hidden");
  appendUserMessage(trimmed);
  els.messageInput.value = "";
  els.messageInput.style.height = "auto";
  setBusy(true);

  const turn = createAssistantTurn();
  let accumulatedText = "";
  let searchCount = 0;

  try {
    const response = await fetch("/api/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: state.sessionId,
        message: trimmed,
      }),
    });

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.detail || `Erro HTTP ${response.status}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";

    const handleSseBlock = (block) => {
      if (!block.trim()) return;
      let eventName = "message";
      const dataLines = [];

      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataLines.push(line.slice(5).trim());
        }
      }

      if (dataLines.length === 0) return;
      const data = JSON.parse(dataLines.join("\n"));

      if (eventName === "session" && data.session_id) {
        state.sessionId = data.session_id;
      } else if (eventName === "tool_call") {
        if (data.name === "buscar_musica_spotify") {
          searchCount += 1;
          turn.toolLabel.textContent = `Validando faixas no Spotify (${searchCount})...`;
        } else if (data.name === "criar_playlist_spotify") {
          turn.toolLabel.textContent = "Criando playlist na sua conta do Spotify...";
        }
      } else if (eventName === "tool_result") {
        if (data.track && !state.tracks.some((t) => t.uri === data.track.uri)) {
          state.tracks.push(data.track);
          renderTracks();
        }
        if (data.playlist) {
          state.playlist = data.playlist;
          renderCreatedPlaylist();
        }
      } else if (eventName === "delta" && data.text) {
        accumulatedText += data.text;
        turn.bubbleEl.classList.remove("hidden");
        turn.bubbleEl.innerHTML = renderMarkdown(accumulatedText);
        scrollToBottom();
      } else if (eventName === "error") {
        turn.toolEl.classList.add("hidden");
        turn.bubbleEl.classList.remove("hidden");
        turn.bubbleEl.innerHTML = `<div class="msg-error">${escapeHtml(data.message)}</div>`;
      } else if (eventName === "done") {
        turn.toolEl.classList.add("hidden");
        const finalText = data.full_text || accumulatedText;
        if (finalText) {
          turn.bubbleEl.classList.remove("hidden");
          turn.bubbleEl.innerHTML = renderMarkdown(finalText);
        }
        if (data.awaiting_approval) {
          els.approvalBar.classList.remove("hidden");
        }
        scrollToBottom();
      }
    };

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() || "";
      for (const block of blocks) {
        handleSseBlock(block);
      }
    }

    if (buffer.trim()) {
      handleSseBlock(buffer);
    }
  } catch (err) {
    turn.toolEl.classList.add("hidden");
    turn.bubbleEl.classList.remove("hidden");
    turn.bubbleEl.innerHTML = `<div class="msg-error">${escapeHtml(err.message)}</div>`;
  } finally {
    setBusy(false);
    els.messageInput.focus();
  }
}

async function resetConversation() {
  if (state.busy) return;
  state.sessionId = null;
  state.tracks = [];
  state.playlist = null;
  renderTracks();
  renderCreatedPlaylist();
  els.approvalBar.classList.add("hidden");

  // Clear messages except welcome card
  Array.from(els.messagesContainer.children).forEach((child) => {
    if (child !== els.welcomeCard) {
      child.remove();
    }
  });
  els.welcomeCard.classList.remove("hidden");

  try {
    const res = await fetch("/api/sessions", { method: "POST" });
    if (res.ok) {
      const data = await res.json();
      state.sessionId = data.session_id;
    }
  } catch {
    // Session will be lazily created on next chat message
  }
}

els.chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  sendMessage(els.messageInput.value);
});

els.messageInput.addEventListener("input", () => {
  els.messageInput.style.height = "auto";
  els.messageInput.style.height = `${Math.min(els.messageInput.scrollHeight, 150)}px`;
});

els.messageInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage(els.messageInput.value);
  }
});

document.querySelectorAll(".starter-chip").forEach((btn) => {
  btn.addEventListener("click", () => {
    sendMessage(btn.dataset.prompt || "");
  });
});

els.approvePublicBtn.addEventListener("click", () => {
  sendMessage("Aprovado! Pode criar a playlist pública no Spotify.");
});

els.approvePrivateBtn.addEventListener("click", () => {
  sendMessage("Aprovado! Pode criar a playlist como privada no Spotify.");
});

els.requestChangesBtn.addEventListener("click", () => {
  els.approvalBar.classList.add("hidden");
  els.messageInput.focus();
});

els.newChatBtn.addEventListener("click", resetConversation);

els.toggleSidebarBtn.addEventListener("click", () => {
  els.sidebar.classList.toggle("open");
});

document.addEventListener("click", (e) => {
  if (
    window.innerWidth <= 900 &&
    els.sidebar.classList.contains("open") &&
    !els.sidebar.contains(e.target) &&
    e.target !== els.toggleSidebarBtn
  ) {
    els.sidebar.classList.remove("open");
  }
});

fetchStatus();
