document.addEventListener("DOMContentLoaded", () => {
  const data = window.WORKFLOW_DATA;

  if (!data) {
    document.getElementById("titulo-tema").textContent =
      "Nenhum dado encontrado. Execute o script fabrica_conteudo.py primeiro.";
    return;
  }

  // 1. Preenche o cabeçalho e métricas
  document.getElementById("titulo-tema").textContent = data.tema;
  document.getElementById("meta-modelo").textContent = data.modelo;
  document.getElementById("meta-duracao").textContent = `${data.duracao_segundos}s`;
  document.getElementById("meta-data").textContent = data.data_execucao;

  // 2. Renderiza os cards superiores do pipeline
  const pipelineContainer = document.getElementById("pipeline-steps");
  const descricoesAgentes = {
    user: "Entrada inicial do tema",
    estrategista: "Briefing e estrutura SEO (JSON)",
    pesquisador: "Embasamento técnico (JSON)",
    redator: "Redação completa (Markdown)",
    crítico: "Revisão e Fact-Checking (JSON)",
  };

  data.interacoes.forEach((item, index) => {
    const agentKey = item.agente.toLowerCase();
    const card = document.createElement("div");
    card.className = "step-card";
    card.innerHTML = `
      <div class="step-header">
        <span class="step-number">Etapa ${index + 1}</span>
        <span class="role-pill">${item.caracteres} chars</span>
      </div>
      <div class="step-title">${item.agente}</div>
      <div class="step-meta">${descricoesAgentes[agentKey] || "Processamento de agente"}</div>
    `;
    card.addEventListener("click", () => {
      ativarAba("timeline");
      const target = document.getElementById(`step-card-${index}`);
      if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
    });
    pipelineContainer.appendChild(card);
  });

  // 3. Renderiza a linha do tempo detalhada das interações
  const timelineContainer = document.getElementById("timeline-container");

  data.interacoes.forEach((item, index) => {
    const agentKey = item.agente.toLowerCase();
    const card = document.createElement("article");
    card.className = "interaction-card";
    card.id = `step-card-${index}`;
    card.dataset.agent = agentKey;

    let statusBadgeHtml = "";
    let conteudoFormatado = item.conteudo;

    // Tenta detectar e formatar JSON (comum no Estrategista, Pesquisador e Crítico)
    const jsonLimpo = extrairJson(item.conteudo);
    if (jsonLimpo) {
      conteudoFormatado = JSON.stringify(jsonLimpo, null, 2);

      // Se for o Crítico, exibe o selo de APROVADO / REPROVADO
      if (jsonLimpo.status) {
        const aprovado = jsonLimpo.status.toUpperCase() === "APROVADO";
        const classeStatus = aprovado ? "status-aprovado" : "status-reprovado";
        const notaTexto = jsonLimpo.nota !== undefined ? ` • Nota: ${jsonLimpo.nota}/10` : "";
        statusBadgeHtml = `<span class="status-pill ${classeStatus}">${jsonLimpo.status}${notaTexto}</span>`;
      }
    }

    const bodyHtml =
      agentKey === "redator" && window.marked
        ? `<div class="markdown-body">${marked.parse(item.conteudo)}</div>`
        : `<pre class="code-block">${escapeHtml(conteudoFormatado)}</pre>`;

    card.innerHTML = `
      <div class="interaction-header">
        <div class="agent-badge">
          <span>#${index + 1} — ${item.agente}</span>
          <span class="role-pill">${item.role}</span>
        </div>
        <div>${statusBadgeHtml}</div>
      </div>
      <div class="interaction-body">
        ${bodyHtml}
      </div>
    `;

    timelineContainer.appendChild(card);
  });

  // 4. Preenche a aba do Artigo Final
  const artigoMd = data.artigo_final || "Nenhum conteúdo gerado pelo redator.";
  document.getElementById("markdown-raw").textContent = artigoMd;
  if (window.marked) {
    document.getElementById("markdown-rendered").innerHTML = marked.parse(artigoMd);
  }

  // 5. Controle de Abas
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => ativarAba(btn.dataset.view));
  });

  // 6. Botões de Copiar e Baixar Markdown
  document.getElementById("btn-copiar-md").addEventListener("click", async () => {
    await navigator.clipboard.writeText(artigoMd);
    const btn = document.getElementById("btn-copiar-md");
    const textoOriginal = btn.textContent;
    btn.textContent = "Copiado!";
    setTimeout(() => (btn.textContent = textoOriginal), 2000);
  });

  document.getElementById("btn-baixar-md").addEventListener("click", () => {
    const blob = new Blob([artigoMd], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = data.arquivo_markdown || "artigo_final.md";
    a.click();
    URL.revokeObjectURL(url);
  });
});

function ativarAba(viewName) {
  document.querySelectorAll(".tab-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === viewName);
  });
  document.querySelectorAll(".view-section").forEach((sec) => {
    sec.classList.toggle("active", sec.id === `view-${viewName}`);
  });
}

function extrairJson(texto) {
  try {
    // Remove blocos ```json ... ``` se o LLM tiver incluído
    const limpo = texto.replace(/^```json\s*/i, "").replace(/```\s*$/i, "").trim();
    if (limpo.startsWith("{") || limpo.startsWith("[")) {
      return JSON.parse(limpo);
    }
  } catch (e) {
    return null;
  }
  return null;
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}