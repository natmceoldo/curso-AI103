# 🎧 Curador Musical • Aplicação Web (Microsoft Foundry)

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![Frontend](https://img.shields.io/badge/Frontend-HTML%20%7C%20CSS%20%7C%20JS-F59E0B)
![Microsoft Foundry](https://img.shields.io/badge/Microsoft%20Foundry-AI%20Agent-5C2D91?logo=microsoftazure&logoColor=white)

Aplicação web completa em **Python (FastAPI)** + **HTML, CSS e JavaScript puro** para conversar com o agente **Curador Musical Especialista e DJ Virtual** hospedado no **Microsoft Foundry**.

---

## Como tudo se conecta (Visão Geral)

Quando você envia uma mensagem na tela, as camadas conversam entre si seguindo esta arquitetura:

```mermaid
flowchart LR
    U(["🧑 Usuário"]) --> FE["🌐 Frontend - index.html + app.js"]
    FE -->|"HTTP JSON /api/*"| API["⚡ FastAPI - backend/main.py"]
    CFG["⚙️ Config .env - backend/config.py"] -.->|"Settings"| API
    CFG -.->|"Endpoint e Agente"| SVC
    API -->|"asyncio.to_thread"| SVC["🔌 FoundryAgentService - backend/agent_service.py"]
    SVC -->|"DefaultAzureCredential"| AUTH["🔐 Azure Identity"]
    SVC -->|"Conversations + Responses API"| MF["☁️ Microsoft Foundry - Agente Hospedado"]
```

### Passo a passo de uma conversa (Diagrama de Sequência)

```mermaid
sequenceDiagram
    autonumber
    actor User as 🧑 Usuário
    participant UI as 🌐 app.js (Navegador)
    participant API as ⚡ main.py (FastAPI)
    participant Svc as 🔌 FoundryAgentService
    participant Foundry as ☁️ Microsoft Foundry

    User->>UI: Digita pedido ("rock nacional anos 90")
    UI->>UI: Mostra bolha do usuário + animação "Selecionando faixas"
    UI->>API: POST /api/chat { message, conversation_id: null }
    API->>Svc: send_message(message, conversation_id)

    alt Primeira mensagem da sessão
        Svc->>Foundry: conversations.create()
        Foundry-->>Svc: Retorna novo conversation_id
    end

    Svc->>Foundry: conversations.items.create(role="user", content)
    Svc->>Foundry: responses.create(conversation_id, agent_reference)
    Foundry-->>Svc: Resposta da playlist em Markdown
    Svc-->>API: (conversation_id, reply_text)
    API-->>UI: 200 OK { conversation_id, reply, agent_name }
    UI->>UI: escapeHtml() + renderMarkdown()
    UI-->>User: Exibe playlist formatada + botão "Copiar"
```

1. **🌐 Navegador (`frontend/`)**: o usuário digita uma mensagem no `index.html`. O `app.js` intercepta o envio e faz uma requisição `POST /api/chat` com `{ message, conversation_id }`.
2. **⚡ Servidor Web (`backend/main.py`)**: o FastAPI valida os dados com Pydantic e encaminha a chamada para o serviço do agente sem travar o servidor (`asyncio.to_thread`).
3. **🔌 Camada de Integração (`backend/agent_service.py`)**: o `FoundryAgentService` autentica via `DefaultAzureCredential`, cria ou reaproveita uma conversa no Microsoft Foundry (`conversations`) e pede uma resposta ao agente hospedado (`responses.create` com `agent_reference`).
4. **🎨 Retorno na Tela**: a resposta em Markdown volta como JSON para o `app.js`, que protege o conteúdo contra XSS (`escapeHtml`) e transforma em HTML formatado (títulos, listas numeradas de faixas e justificativas).

---

## Estrutura do Projeto

```text
aula-10/
├── 🎵 agentInstructions.md     # Regras e personalidade do agente Curador Musical
├── 🔒 .env                     # Suas variáveis locais (NÃO vai para o Git)
├── 📄 .env.example             # Modelo de variáveis para compartilhar no repositório
├── 🙈 .gitignore               # Lista de arquivos/pastas ignorados pelo Git
├── 📦 requirements.txt         # Bibliotecas Python necessárias
├── 📘 README.md                # Este guia didático do projeto
├── 🐍 backend/
│   ├── __init__.py             # Marca a pasta como um pacote Python
│   ├── config.py               # Carrega e valida configurações do .env e caminhos
│   ├── agent_service.py        # Comunica com o Microsoft Foundry (SDK da Azure)
│   └── main.py                 # Servidor FastAPI (rotas da API + arquivos estáticos)
├── 🎨 frontend/
│   ├── index.html              # Estrutura da página web (HTML semântico)
│   ├── css/
│   │   └── styles.css          # Visual dark estilo estúdio/vinil e responsividade
│   └── js/
│       └── app.js              # Lógica do chat, chamadas fetch e renderização Markdown
└── 🧪 tests/
    └── test_app.py             # Testes automatizados com simulação (mock) da Azure
```

---

## O que cada arquivo faz

### Arquivos de Configuração e Documentação

| Arquivo | Papel no Projeto | Vai para o Git? |
| :--- | :--- | :---: |
| `agentInstructions.md` | Prompt/regras da persona DJ Virtual | ✅ Sim |
| `.env.example` | Modelo de variáveis de ambiente | ✅ Sim |
| `.env` | Credenciais e valores reais locais | ❌ Não |
| `.gitignore` | Protege segredos e ignora caches | ✅ Sim |
| `requirements.txt` | Lista de pacotes Python | ✅ Sim |

- **🎵 `agentInstructions.md`**: contém o prompt de sistema do agente (papel de DJ Virtual, fluxo de descoberta com 2–3 perguntas, regras de curadoria de 10–15 faixas e formato de saída). A aplicação lê esse arquivo apenas para exibi-lo no modal *"Ver Instruções do Agente"*; a execução real das instruções acontece no agente hospedado no Microsoft Foundry.
- **📄 `.env.example`**: modelo seguro que mostra quais variáveis precisam ser configuradas (`PROJECT_ENDPOINT`, `AGENT_NAME`, `AGENT_VERSION`, `HOST`, `PORT`). Pode ser enviado ao Git sem expor segredos.
- **🔒 `.env`**: arquivo local com os valores reais do seu projeto no Microsoft Foundry. Ele é lido automaticamente quando a aplicação inicia e fica protegido pelo `.gitignore`.
- **🙈 `.gitignore`**: evita que arquivos gerados automaticamente ou sensíveis (como `__pycache__/`, `.venv/`, `.env`, caches de teste e arquivos de sistema) entrem no histórico do Git.
- **📦 `requirements.txt`**: lista as dependências Python do projeto (`azure-ai-projects==2.3.0`, `azure-identity`, `python-dotenv`, `openai<3`, `fastapi`, `uvicorn[standard]` e `pydantic`).

---

### Backend Python (`backend/`)

#### Diagrama de Estados da Conexão (`FoundryAgentService`)

```mermaid
flowchart TD
    Start(["GET /api/health ou POST /api/chat"]) --> Check{"settings.is_configured?"}
    Check -->|"Não - vazio ou your_..."| Unconf["🟡 status: unconfigured - HTTP 503 no /api/chat"]
    Check -->|"Sim"| Connect["_ensure_client com Lock"]
    Connect --> Auth{"DefaultAzureCredential + agents.get"}
    Auth -->|"Sucesso"| Ready["🟢 status: ready - Cliente em memória"]
    Auth -->|"Falha de login ou rede"| Err["🔴 status: error - HTTP 502 no /api/chat"]
```

- **📌 `backend/__init__.py`**: arquivo simples que transforma a pasta `backend/` em um pacote Python importável, permitindo comandos como `python -m backend.main` e `from backend.main import app`.

- **⚙️ `backend/config.py`**:
  - Usa `Path(__file__).resolve()` para descobrir a pasta raiz (`aula-10/`) de forma confiável, independentemente de onde o comando foi executado.
  - Carrega o `.env` com `load_dotenv(...)`.
  - Define a classe imutável `Settings` e a função `get_settings()`.
  - A propriedade `is_configured` verifica se `PROJECT_ENDPOINT` e `AGENT_NAME` foram realmente preenchidos (e não continuam com textos de exemplo como `your_...`).

- **🔌 `backend/agent_service.py`**:
  - Encapsula toda a comunicação com a Azure dentro da classe `FoundryAgentService`.
  - Usa **inicialização preguiçosa (lazy initialization)** em `_ensure_client()` com `threading.Lock()`: o servidor sobe mesmo se o `.env` ainda não estiver pronto, e a conexão com `DefaultAzureCredential` + `AIProjectClient` é criada apenas na primeira necessidade e reaproveitada depois.
  - `health_check()` informa à interface se o agente está pronto (`ready`), sem configuração (`unconfigured`) ou com erro de acesso (`error`).
  - `create_conversation()` abre uma thread persistente no Foundry (`openai_client.conversations.create()`).
  - `send_message()` adiciona a mensagem do usuário na conversa, chama `openai_client.responses.create(...)` passando `agent_reference` (`name`, `id` e opcionalmente `version`) e extrai o texto final da resposta em `_extract_response_text()`.
  - Converte falhas de configuração ou conexão em exceções próprias (`AgentConfigurationError` e `AgentInvocationError`) com mensagens claras.

- **⚡ `backend/main.py`**:
  - Cria a aplicação **FastAPI** com gerenciamento de ciclo de vida (`lifespan`) para fechar clientes da Azure ao encerrar o servidor.
  - Valida entrada e saída com modelos Pydantic (`ChatRequest`, `ChatResponse`, `ConversationResponse`).
  - Usa `asyncio.to_thread(...)` nas chamadas ao `agent_service` para que o SDK síncrono da Azure não bloqueie outras requisições.
  - Publica `/css` e `/js` via `StaticFiles` e entrega `frontend/index.html` na rota `/`.

#### Mapa de Rotas da API (`main.py`)

| Método | Rota | Descrição | Códigos HTTP |
| :---: | :--- | :--- | :--- |
| `GET` | `/` | Entrega a interface web (`index.html`) | `200`, `404` |
| `GET` | `/api/health` | Verifica configuração e conexão com o Foundry | `200` |
| `GET` | `/api/agent` | Retorna metadados e conteúdo de `agentInstructions.md` | `200` |
| `POST` | `/api/conversations` | Cria uma nova conversa no Microsoft Foundry | `200`, `502`, `503` |
| `POST` | `/api/chat` | Envia mensagem ao agente e retorna a resposta | `200`, `422`, `502`, `503` |

---

### Frontend (`frontend/`)

```text
┌─────────────────────────────────────────────────────────────────────┐
│ 🎧 Curador Musical   │ Sessão de Curadoria            [Limpar Chat] │
├──────────────────────┼──────────────────────────────────────────────┤
│ [ + Nova Sessão ]    │         ||| Equalizador |||                  │
│                      │      O que vamos ouvir hoje?                 │
│ ┌──────────────────┐ │                                              │
│ │ Foundry Agent    │ │  [Direção Noturna] [Fusão] [Inglês]          │
│ │ 🟢 Conectado     │ │                                              │
│ └──────────────────┘ │  ┌───────────────────────┐                   │
│                      │  │ Bolha do Usuário      │ (direita)         │
│ Começar com uma vibe │  └───────────────────────┘                   │
│  • 🎧 Descoberta     │  ┌───────────────────────────────────┐       │
│  • 🎸 Rock 90s       │  │ Resposta em Markdown + [Copiar]   │ (esq.)│
│  • 🌙 Estudo Lo-fi   │  └───────────────────────────────────┘       │
│  • ⚡ Corrida BPM    ├──────────────────────────────────────────────┤
│                      │ [ Peça uma playlist ou cite um artista... ↗ ]│
│ [Ver Instruções]     │  Enter para enviar • Shift+Enter nova linha  │
└──────────────────────┴──────────────────────────────────────────────┘
```

- **🧱 `frontend/index.html`**:
  - Define a estrutura semântica da página dividida em barra lateral (`<aside id="sidebar">`) e área principal de chat (`<main class="chat-main">`).
  - Inclui o cartão de status do agente, botões de atalho com `data-prompt` (para testar o modo descoberta e estilos de playlist com um clique), área de mensagens, formulário do rodapé e modal de instruções.

- **🎨 `frontend/css/styles.css`**:
  - Define variáveis CSS em `:root` (cores escuras, gradientes âmbar/coral, fontes e raios de borda).
  - Estiliza o ícone de disco de vinil, o equalizador animado da tela inicial, o indicador de digitação e os itens numerados das playlists.
  - Usa `@media (max-width: 860px)` para transformar a barra lateral em um menu deslizante no celular.

- **🧠 `frontend/js/app.js`**:
  - Mantém o estado da sessão no objeto `state` (`conversationId`, `isSending`, `agentName`).
  - Ao carregar a página, chama `fetchHealthStatus()` (`GET /api/health`) e `loadAgentInstructions()` (`GET /api/agent`).
  - Em `sendMessage()`, envia a mensagem via `fetch("/api/chat", ...)`, mostra o indicador de carregamento e guarda o `conversation_id` retornado para manter o contexto nas próximas perguntas.
  - Em `renderMarkdown()`, aplica primeiro `escapeHtml()` (proteção contra XSS) e depois converte títulos, listas ordenadas/não ordenadas, citações, negrito, itálico e código inline em HTML.
  - Adiciona um botão **Copiar** em cada resposta do agente para copiar playlists facilmente.

---

### Testes (`tests/`)

- **🧪 `tests/test_app.py`**:
  - Contém a suíte `BackendUnitTests` usando o módulo padrão `unittest` e `unittest.mock`.
  - Testa quatro cenários sem precisar de internet nem credenciais reais na Azure:
    1. Comportamento quando o `.env` ainda tem valores de exemplo (`unconfigured` e `AgentConfigurationError`).
    2. Fluxo completo de envio com `AIProjectClient` e `DefaultAzureCredential` simulados (`mock`), validando `agent_reference` e extração de texto.
    3. Tratamento de erro quando a resposta do Foundry volta com `status="failed"`.
    4. Registro de todas as rotas da API e existência dos arquivos `index.html`, `styles.css`, `app.js` e `agentInstructions.md`.

---

## Como Configurar e Executar Localmente

> [!IMPORTANT]
> Certifique-se de que o agente já está publicado no **Microsoft Foundry** e de que você tem permissão de acesso ao projeto no Azure antes de iniciar o servidor.

1. **📥 Entre na pasta `aula-10`, ative o ambiente virtual e instale as dependências:**

   ```powershell
   cd aula-10
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. **🔐 Faça login no Azure** (necessário para o `DefaultAzureCredential` autenticar localmente):

   ```powershell
   az login
   ```

3. **⚙️ Preencha o arquivo `.env`** com os dados do seu projeto e agente no Microsoft Foundry:

   | Variável | Obrigatória? | Exemplo / Descrição |
   | :--- | :---: | :--- |
   | `PROJECT_ENDPOINT` | ✅ Sim | `https://seu-recurso.services.ai.azure.com/api/projects/seu-projeto` |
   | `AGENT_NAME` | ✅ Sim | Nome do agente publicado no Microsoft Foundry |
   | `AGENT_VERSION` | ➖ Opcional | Versão específica (deixe vazio para usar a mais recente) |
   | `HOST` | ➖ Opcional | `127.0.0.1` |
   | `PORT` | ➖ Opcional | `8000` |

4. **▶️ Inicie a aplicação web:**

   ```powershell
   python -m backend.main
   ```

5. **🌐 Acesse no navegador:** `http://127.0.0.1:8000`

> [!TIP]
> Se o cartão lateral mostrar **"Configurar .env"** ou **"Erro de Conexão"**, verifique se o `.env` está salvo sem espaços extras e se o `az login` foi feito na assinatura correta.

---

## Como Rodar os Testes

Dentro da pasta `aula-10` (com o `.venv` ativado):

```powershell
python -m unittest discover -s tests -v
```
