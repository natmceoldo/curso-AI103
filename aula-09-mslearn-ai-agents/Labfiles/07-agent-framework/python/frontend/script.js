"use strict";

const DEFAULT_EXPENSES = [
  { date: "07-Mar-2025", description: "taxi", amount: 24.0 },
  { date: "07-Mar-2025", description: "dinner", amount: 65.5 },
  { date: "07-Mar-2025", description: "hotel", amount: 125.9 },
];

const CLAIM_RECIPIENT = "reembolso@contoso.com";
const CLAIM_SUBJECT = "Solicitação de Reembolso";

let expenses = DEFAULT_EXPENSES.map((item) => ({ ...item }));

const elements = {
  expensesTbody: document.getElementById("expenses-tbody"),
  itemsCount: document.getElementById("items-count"),
  tableTotal: document.getElementById("table-total"),
  resetBtn: document.getElementById("reset-expenses-btn"),
  addExpenseForm: document.getElementById("add-expense-form"),
  dateInput: document.getElementById("expense-date"),
  descriptionInput: document.getElementById("expense-description"),
  amountInput: document.getElementById("expense-amount"),
  formFeedback: document.getElementById("form-feedback"),
  agentCommandForm: document.getElementById("agent-command-form"),
  promptInput: document.getElementById("agent-prompt"),
  runAgentBtn: document.getElementById("run-agent-btn"),
  statusBadge: document.getElementById("agent-status-badge"),
  outputEmptyState: document.getElementById("output-empty-state"),
  outputResult: document.getElementById("output-result"),
  emailTo: document.getElementById("email-to"),
  emailSubject: document.getElementById("email-subject"),
  emailIntro: document.getElementById("email-intro"),
  emailItemsList: document.getElementById("email-items-list"),
  emailTotal: document.getElementById("email-total"),
  toolCallTag: document.querySelector(".tool-call-tag"),
  emailPreview: document.querySelector(".email-preview"),
  agentFinalBox: document.querySelector(".agent-final-box"),
  agentFinalMessage: document.getElementById("agent-final-message"),
  executionTimestamp: document.getElementById("execution-timestamp"),
};

function formatAmount(value) {
  return Number(value).toFixed(2);
}

function calculateTotal(items) {
  const totalInCents = items.reduce((sum, item) => sum + Math.round(item.amount * 100), 0);
  return totalInCents / 100;
}

function renderExpensesTable() {
  elements.expensesTbody.innerHTML = "";

  if (expenses.length === 0) {
    const emptyRow = document.createElement("tr");
    const emptyCell = document.createElement("td");
    emptyCell.colSpan = 4;
    emptyCell.className = "empty-table-cell";
    emptyCell.textContent = "Nenhuma despesa cadastrada. Adicione um item abaixo ou restaure o padrão.";
    emptyRow.appendChild(emptyCell);
    elements.expensesTbody.appendChild(emptyRow);
  } else {
    expenses.forEach((expense, index) => {
      const row = document.createElement("tr");

      const dateCell = document.createElement("td");
      dateCell.textContent = expense.date;

      const descriptionCell = document.createElement("td");
      descriptionCell.textContent = expense.description;

      const amountCell = document.createElement("td");
      amountCell.className = "col-amount";
      amountCell.textContent = formatAmount(expense.amount);

      const actionCell = document.createElement("td");
      actionCell.className = "col-action";

      const removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.className = "btn-remove";
      removeBtn.textContent = "Remover";
      removeBtn.setAttribute("aria-label", `Remover despesa ${expense.description}`);
      removeBtn.addEventListener("click", () => {
        expenses.splice(index, 1);
        renderExpensesTable();
      });

      actionCell.appendChild(removeBtn);
      row.append(dateCell, descriptionCell, amountCell, actionCell);
      elements.expensesTbody.appendChild(row);
    });
  }

  const total = calculateTotal(expenses);
  elements.itemsCount.textContent = String(expenses.length);
  elements.tableTotal.textContent = formatAmount(total);
}

function setStatusBadge(state, label) {
  elements.statusBadge.className = `status-badge status-${state}`;
  elements.statusBadge.textContent = label;
}

function handleAddExpense(event) {
  event.preventDefault();
  elements.formFeedback.textContent = "";

  const date = elements.dateInput.value.trim();
  const description = elements.descriptionInput.value.trim();
  const rawAmount = elements.amountInput.value.trim();
  const amount = Number.parseFloat(rawAmount);

  if (!date) {
    elements.formFeedback.textContent = "Informe a data da despesa.";
    elements.dateInput.focus();
    return;
  }

  if (!description) {
    elements.formFeedback.textContent = "Informe a descrição da despesa.";
    elements.descriptionInput.focus();
    return;
  }

  if (!rawAmount || Number.isNaN(amount) || amount <= 0) {
    elements.formFeedback.textContent = "Informe um valor numérico maior que zero.";
    elements.amountInput.focus();
    return;
  }

  expenses.push({
    date,
    description,
    amount: Math.round(amount * 100) / 100,
  });

  renderExpensesTable();
  elements.addExpenseForm.reset();
  elements.dateInput.focus();
}

/**
 * Simula a ferramenta @tool submit_claim(to, subject, body) do arquivo agent-framework.py.
 */
function submitClaim({ to, subject, prompt, items, total }) {
  elements.emailTo.textContent = to;
  elements.emailSubject.textContent = subject;
  elements.emailIntro.textContent =
    `Olá equipe financeira, segue a solicitação referente ao comando "${prompt}":`;

  elements.emailItemsList.innerHTML = "";
  items.forEach((item) => {
    const listItem = document.createElement("li");
    listItem.textContent = `${item.date} — ${item.description}: ${formatAmount(item.amount)}`;
    elements.emailItemsList.appendChild(listItem);
  });

  elements.emailTotal.textContent = formatAmount(total);
}

function showExecutionResult({ isError, statusLabel, agentMessage }) {
  elements.outputEmptyState.classList.add("is-hidden");
  elements.outputResult.classList.remove("is-hidden");
  elements.toolCallTag.classList.toggle("is-hidden", isError);
  elements.emailPreview.classList.toggle("is-hidden", isError);

  setStatusBadge(isError ? "error" : "done", statusLabel);
  elements.agentFinalBox.classList.toggle("is-error", isError);
  elements.agentFinalMessage.textContent = agentMessage;
  elements.executionTimestamp.textContent = new Date().toLocaleTimeString("pt-BR");
}

function handleRunAgent(event) {
  event.preventDefault();

  const prompt = elements.promptInput.value.trim();
  if (!prompt) {
    showExecutionResult({
      isError: true,
      statusLabel: "Comando vazio",
      agentMessage: "Informe um comando para que o AgenteReembolso possa processar a solicitação.",
    });
    elements.promptInput.focus();
    return;
  }

  if (expenses.length === 0) {
    showExecutionResult({
      isError: true,
      statusLabel: "Sem despesas",
      agentMessage: "Não há despesas na tabela para incluir na solicitação de reembolso.",
    });
    return;
  }

  elements.runAgentBtn.disabled = true;
  elements.runAgentBtn.textContent = "Executando...";
  setStatusBadge("running", "Processando...");

  window.setTimeout(() => {
    const total = calculateTotal(expenses);

    submitClaim({
      to: CLAIM_RECIPIENT,
      subject: CLAIM_SUBJECT,
      prompt,
      items: expenses,
      total,
    });

    showExecutionResult({
      isError: false,
      statusLabel: "Concluído",
      agentMessage:
        `Sua solicitação de reembolso com ${expenses.length} ` +
        `${expenses.length === 1 ? "item" : "itens"} (total de ${formatAmount(total)}) ` +
        `foi enviada com sucesso para ${CLAIM_RECIPIENT} usando a ferramenta submit_claim.`,
    });

    elements.runAgentBtn.disabled = false;
    elements.runAgentBtn.textContent = "Executar Agente";
  }, 300);
}

function handleResetExpenses() {
  expenses = DEFAULT_EXPENSES.map((item) => ({ ...item }));
  elements.formFeedback.textContent = "";
  renderExpensesTable();
}

function init() {
  renderExpensesTable();
  elements.addExpenseForm.addEventListener("submit", handleAddExpense);
  elements.agentCommandForm.addEventListener("submit", handleRunAgent);
  elements.resetBtn.addEventListener("click", handleResetExpenses);
}

init();
