const state = {
  conversationId: null,
  isSending: false,
  agentName: "Curador Musical",
};

const elements = {
  sidebar: document.getElementById("sidebar"),
  sidebarBackdrop: document.getElementById("sidebar-backdrop"),
  openSidebarBtn: document.getElementById("open-sidebar-btn"),
  closeSidebarBtn: document.getElementById("close-sidebar-btn"),
  newChatBtn: document.getElementById("new-chat-btn"),
  headerNewChatBtn: document.getElementById("header-new-chat-btn"),
  statusPill: document.getElementById("status-pill"),
  statusAgentName: document.getElementById("status-agent-name"),
  statusMessage: document.getElementById("status-message"),
  conversationLabel: document.getElementById("conversation-label"),
  errorBanner: document.getElementById("error-banner"),
  errorBannerText: document.getElementById("error-banner-text"),
  dismissErrorBtn: document.getElementById("dismiss-error-btn"),
  messagesContainer: document.getElementById("messages-container"),
  welcomeState: document.getElementById("welcome-state"),
  chatForm: document.getElementById("chat-form"),
  messageInput: document.getElementById("message-input"),
  sendBtn: document.getElementById("send-btn"),
  openInstructionsBtn: document.getElementById("open-instructions-btn"),
  instructionsModal: document.getElementById("instructions-modal"),
  closeModalBtn: document.getElementById("close-modal-btn"),
  instructionsContent: document.getElementById("instructions-content"),
};

function escapeHtml(text) {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatInlineMarkdown(escapedLine) {
  return escapedLine
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*]+)\*/g, "<em>$1</em>");
}

function renderMarkdown(markdownText) {
  const escaped = escapeHtml(markdownText || "").replace(/\r\n/g, "\n");
  const lines = escaped.split("\n");
  const html = [];
  let listType = null;

  const closeList = () => {
    if (listType) {
      html.push(`</${listType}>`);
      listType = null;
    }
  };

  for (const rawLine of lines) {
    const line = rawLine.trim();

    if (!line) {
      closeList();
      continue;
    }

    const headingMatch = line.match(/^(#{1,3})\s+(.+)$/);
    if (headingMatch) {
      closeList();
      const level = headingMatch[1].length;
      html.push(`<h${level}>${formatInlineMarkdown(headingMatch[2])}</h${level}>`);
      continue;
    }

    const orderedMatch = line.match(/^\d+\.\s+(.+)$/);
    if (orderedMatch) {
      if (listType !== "ol") {
        closeList();
        listType = "ol";
        html.push("<ol>");
      }
      html.push(`<li>${formatInlineMarkdown(orderedMatch[1])}</li>`);
      continue;
    }

    const unorderedMatch = line.match(/^[-*]\s+(.+)$/);
    if (unorderedMatch) {
      if (listType !== "ul") {
        closeList();
        listType = "ul";
        html.push("<ul>");
      }
      html.push(`<li>${formatInlineMarkdown(unorderedMatch[1])}</li>`);
      continue;
    }

    const quoteMatch = line.match(/^&gt;\s?(.*)$/);
    if (quoteMatch) {
      closeList();
      html.push(`<blockquote>${formatInlineMarkdown(quoteMatch[1])}</blockquote>`);
      continue;
    }

    closeList();
    html.push(`<p>${formatInlineMarkdown(line)}</p>`);
  }

  closeList();
  return html.join("");
}

function showError(message) {
  elements.errorBannerText.textContent = message;
  elements.errorBanner.classList.remove("hidden");
}

function hideError() {
  elements.errorBanner.classList.add("hidden");
  elements.errorBannerText.textContent = "";
}

function setSidebarOpen(isOpen) {
  elements.sidebar.classList.toggle("open", isOpen);
  elements.sidebarBackdrop.classList.toggle("visible", isOpen);
}

function autoResizeInput() {
  const input = elements.messageInput;
  input.style.height = "auto";
  input.style.height = `${Math.min(input.scrollHeight, 160)}px`;
}

function scrollToBottom() {
  elements.messagesContainer.scrollTop = elements.messagesContainer.scrollHeight;
}

function appendMessage(role, content) {
  elements.welcomeState.classList.add("hidden");

  const row = document.createElement("article");
  row.className = `message-row ${role}`;

  const meta = document.createElement("div");
  meta.className = "message-meta";

  const author = document.createElement("span");
  author.textContent = role === "user" ? "Você" : state.agentName;
  meta.appendChild(author);

  if (role === "assistant") {
    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "copy-btn";
    copyBtn.textContent = "Copiar";
    copyBtn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(content);
        copyBtn.textContent = "Copiado!";
        setTimeout(() => {
          copyBtn.textContent = "Copiar";
        }, 1600);
      } catch {
        copyBtn.textContent = "Erro ao copiar";
      }
    });
    meta.appendChild(copyBtn);
  }

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";

  if (role === "assistant") {
    bubble.classList.add("markdown-body");
    bubble.innerHTML = renderMarkdown(content);
  } else {
    bubble.textContent = content;
  }

  row.appendChild(meta);
  row.appendChild(bubble);
  elements.messagesContainer.appendChild(row);
  scrollToBottom();
  return row;
}

function appendTypingIndicator() {
  elements.welcomeState.classList.add("hidden");

  const row = document.createElement("article");
  row.className = "message-row assistant";
  row.id = "typing-row";

  const meta = document.createElement("div");
  meta.className = "message-meta";
  meta.textContent = state.agentName;

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";
  bubble.innerHTML = `
    <div class="typing-indicator">
      <span>Selecionando faixas</span>
      <span class="typing-dots" aria-hidden="true"><span></span><span></span><span></span></span>
    </div>
  `;

  row.appendChild(meta);
  row.appendChild(bubble);
  elements.messagesContainer.appendChild(row);
  scrollToBottom();
  return row;
}

function updateConversationLabel() {
  if (!state.conversationId) {
    elements.conversationLabel.textContent = "Nova conversa pronta";
    return;
  }
  const shortId = state.conversationId.slice(-8);
  elements.conversationLabel.textContent = `Conversa ativa • #${shortId}`;
}

function resetChat() {
  state.conversationId = null;
  hideError();
  updateConversationLabel();

  const messageRows = elements.messagesContainer.querySelectorAll(".message-row");
  messageRows.forEach((node) => node.remove());
  elements.welcomeState.classList.remove("hidden");
  elements.messageInput.focus();
  setSidebarOpen(false);
}

async function fetchHealthStatus() {
  try {
    const response = await fetch("/api/health");
    const data = await response.json();

    const pillMap = {
      ready: { label: "Conectado", className: "status-ready" },
      unconfigured: { label: "Configurar .env", className: "status-unconfigured" },
      error: { label: "Erro de Conexão", className: "status-error" },
    };

    const pillInfo = pillMap[data.status] || pillMap.error;
    elements.statusPill.textContent = pillInfo.label;
    elements.statusPill.className = `status-pill ${pillInfo.className}`;
    elements.statusAgentName.textContent = data.agent_name || "Agente não definido";
    elements.statusMessage.textContent = data.message || "";

    if (data.agent_name) {
      state.agentName = data.agent_name;
    }
  } catch {
    elements.statusPill.textContent = "Offline";
    elements.statusPill.className = "status-pill status-error";
    elements.statusMessage.textContent = "Não foi possível consultar o backend Python.";
  }
}

async function loadAgentInstructions() {
  try {
    const response = await fetch("/api/agent");
    const data = await response.json();
    elements.instructionsContent.innerHTML = data.instructions
      ? renderMarkdown(data.instructions)
      : "<p>Arquivo agentInstructions.md não encontrado.</p>";
  } catch {
    elements.instructionsContent.innerHTML = "<p>Erro ao carregar as instruções do agente.</p>";
  }
}

async function sendMessage(rawText) {
  const message = rawText.trim();
  if (!message || state.isSending) {
    return;
  }

  hideError();
  state.isSending = true;
  elements.sendBtn.disabled = true;
  elements.messageInput.value = "";
  autoResizeInput();
  setSidebarOpen(false);

  appendMessage("user", message);
  const typingRow = appendTypingIndicator();

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        conversation_id: state.conversationId,
      }),
    });

    const data = await response.json();
    typingRow.remove();

    if (!response.ok) {
      showError(data.detail || "Falha ao obter resposta do agente no Microsoft Foundry.");
      return;
    }

    state.conversationId = data.conversation_id;
    if (data.agent_name) {
      state.agentName = data.agent_name;
    }
    updateConversationLabel();
    appendMessage("assistant", data.reply);
  } catch {
    typingRow.remove();
    showError("Erro de rede ao se comunicar com o servidor backend.");
  } finally {
    state.isSending = false;
    elements.sendBtn.disabled = false;
    elements.messageInput.focus();
  }
}

function bindEvents() {
  elements.chatForm.addEventListener("submit", (event) => {
    event.preventDefault();
    sendMessage(elements.messageInput.value);
  });

  elements.messageInput.addEventListener("input", autoResizeInput);

  elements.messageInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendMessage(elements.messageInput.value);
    }
  });

  document.querySelectorAll("[data-prompt]").forEach((button) => {
    button.addEventListener("click", () => {
      const prompt = button.getAttribute("data-prompt");
      if (prompt) {
        sendMessage(prompt);
      }
    });
  });

  elements.newChatBtn.addEventListener("click", resetChat);
  elements.headerNewChatBtn.addEventListener("click", resetChat);
  elements.dismissErrorBtn.addEventListener("click", hideError);

  elements.openSidebarBtn.addEventListener("click", () => setSidebarOpen(true));
  elements.closeSidebarBtn.addEventListener("click", () => setSidebarOpen(false));
  elements.sidebarBackdrop.addEventListener("click", () => setSidebarOpen(false));

  elements.openInstructionsBtn.addEventListener("click", () => {
    elements.instructionsModal.classList.remove("hidden");
  });
  elements.closeModalBtn.addEventListener("click", () => {
    elements.instructionsModal.classList.add("hidden");
  });
  elements.instructionsModal.addEventListener("click", (event) => {
    if (event.target === elements.instructionsModal) {
      elements.instructionsModal.classList.add("hidden");
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !elements.instructionsModal.classList.contains("hidden")) {
      elements.instructionsModal.classList.add("hidden");
    }
  });
}

bindEvents();
fetchHealthStatus();
loadAgentInstructions();

