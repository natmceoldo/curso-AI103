# 🎧 Curador Musical AI — Microsoft Foundry + Spotify

Um agente de inteligência artificial especializado em **curadoria musical**, construído com o **Microsoft Agent Framework**, **Microsoft AI Foundry** e **Spotify Web API (Spotipy)**.

O agente conversa com você para entender o clima da playlist, valida **todas as faixas no catálogo real do Spotify** antes de sugeri-las (evitando alucinações) e **só cria a playlist na sua conta após a sua aprovação explícita** (*Human-in-the-Loop*).

---

## ✨ O que este projeto faz

- **Descoberta de contexto**: faz perguntas rápidas caso o pedido seja vago (ex.: *"cria uma playlist"*) ou avança direto quando o tema já está claro.
- **Curadoria sem alucinação**: busca cada faixa na API do Spotify via `buscar_musica_spotify` para obter o nome oficial, artista, capa do álbum, link e `spotify:track:...` URI real.
- **Aprovação humana (*Human-in-the-Loop*)**: apresenta título, descrição e tracklist numerada com justificativa, aguardando sua confirmação antes de alterar sua conta.
- **Interface Web + CLI**: você pode interagir tanto pelo navegador (**FastAPI + SSE streaming + prévia visual das faixas**) quanto pelo terminal (`spotify_agent.py`).

---

## 🏗️ Arquitetura do Projeto

O projeto separa a **inteligência do agente e ferramentas** (`spotify_agent.py`) da **camada web e streaming** (`web_app.py` + `static/`), permitindo reutilizar exatamente o mesmo agente tanto no terminal quanto no navegador.

```mermaid
flowchart LR
    User["👤 Usuário\n(Navegador ou CLI)"]

    subgraph Web["🌐 Interface Web (FastAPI)"]
        UI["static/index.html + app.js\nChat SSE, Prévia de Faixas & Botões de Aprovação"]
        API["web_app.py\n/api/status · /api/chat/stream · /api/spotify/*"]
    end

    subgraph Core["🤖 Núcleo do Agente (spotify_agent.py)"]
        Agent["Agent: CuradorSpotify\n(Microsoft Agent Framework)"]
        Prompt["prompts/curator_spotify.md\nRegras & Fluxo em 4 Fases"]
        Tools["Ferramentas (@tool)\n1. buscar_musica_spotify\n2. criar_playlist_spotify"]
    end

    subgraph Cloud["☁️ Serviços Externos"]
        Foundry["Microsoft AI Foundry\n(FoundryChatClient + AzureCliCredential)"]
        Spotify["Spotify Web API\n(OAuth2 + Catálogo + Playlists)"]
    end

    User --> UI
    UI <-->|"HTTP / SSE (tempo real)"| API
    API <--> Agent
    User -.->|"Modo Terminal (python spotify_agent.py)"| Agent
    Prompt --> Agent
    Agent <--> Foundry
    Agent --> Tools
    Tools <--> Spotify
```

---

## 🔄 Fluxo Completo de Conversa e Aprovação

O comportamento do agente segue um fluxo em **4 fases**, garantindo que nenhuma música inventada chegue à lista e nenhuma playlist seja criada sem autorização:

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuário
    participant W as Interface Web / CLI
    participant A as Agente (Foundry LLM)
    participant S as Spotify API

    U->>W: "Rock nacional anos 90 para churrasco"
    W->>A: Envia mensagem + sessão da conversa

    Note over A: Fase 1 — Entende contexto<br/>(se vago, faz 2-3 perguntas)
    Note over A: Fase 2 — Curadoria & Validação

    loop Para cada música escolhida (8 a 12 faixas)
        A->>S: buscar_musica_spotify(musica, artista)
        S-->>A: ENCONTRADA | URI real + Capa + Link
        A-->>W: Evento SSE (tool_result -> card na barra lateral)
    end

    Note over A: Fase 3 — Proposta (Human-in-the-Loop)
    A-->>W: Título + Descrição + Tracklist + Pedido de aprovação
    W-->>U: Exibe lista + barra "Aprovar e Criar Playlist"

    U->>W: Clica em "✓ Aprovar e Criar Playlist" (ou digita "aprovado")
    W->>A: Confirmação na mesma sessão

    Note over A: Fase 4 — Execução no Spotify
    A->>S: criar_playlist_spotify(nome, descricao, track_uris, publica)
    S-->>A: SUCESSO! Link da playlist criada
    A-->>W: Entrega link clicável + card "Abrir no Spotify"
```

---

## 🔐 Como funciona a autenticação (Azure + Spotify)

O projeto integra duas autenticações independentes:

```mermaid
flowchart TD
    subgraph Azure["1. Autenticação Microsoft AI Foundry"]
        AZ1["Executar: az login"] --> AZ2["AzureCliCredential()"]
        AZ2 --> AZ3["FoundryChatClient\n(PROJECT_ENDPOINT + MODEL_DEPLOYMENT_NAME)"]
    end

    subgraph Spoti["2. Autenticação Spotify (OAuth2)"]
        SP1["SPOTIPY_CLIENT_ID / SECRET / REDIRECT_URI"] --> SP2{"Token em .cache?"}
        SP2 -- "Sim (válido)" --> SP3["Usa token salvo automaticamente"]
        SP2 -- "Não" --> SP4["Usuário clica em 'Conectar ao Spotify'\n(ou executa o CLI na 1ª vez)"]
        SP4 --> SP5["Autoriza no navegador -> salva .cache"]
    end
```

---

## 📁 Estrutura de Arquivos

| Arquivo / Pasta | Função |
| --- | --- |
| [`spotify_agent.py`](spotify_agent.py) | Núcleo do agente: ferramentas `@tool` (`buscar_musica_spotify` e `criar_playlist_spotify`), carregamento do prompt, factory `create_curator_agent()` e modo CLI. |
| [`prompts/curator_spotify.md`](prompts/curator_spotify.md) | *System Prompt* que define a persona de DJ/Curador e as 4 fases obrigatórias de trabalho. |
| [`web_app.py`](web_app.py) | Servidor **FastAPI** com endpoints REST e streaming **SSE** (`/api/chat/stream`), gerenciamento de sessões e fluxo OAuth do Spotify para a web. |
| [`static/index.html`](static/index.html) | Estrutura da página web (barra lateral com status do Spotify, prévia das faixas validadas e área de chat). |
| [`static/styles.css`](static/styles.css) | Tema escuro inspirado no Spotify, responsivo para desktop e mobile. |
| [`static/app.js`](static/app.js) | Consumo do stream SSE, renderização incremental em Markdown, cards das músicas em tempo real e barra de aprovação rápida. |
| [`.env.example`](.env.example) | Modelo das variáveis de ambiente necessárias. |
| [`requirements.txt`](requirements.txt) | Dependências Python do projeto. |

---

## ⚙️ Passo a Passo de Configuração

### 1. Pré-requisitos

- **Python 3.10+**
- **Azure CLI** instalado e autenticado (`az login`) com acesso a um projeto no **Microsoft AI Foundry**
- Conta no **Spotify** e um App criado no [Spotify Developer Dashboard](https://developer.spotify.com/dashboard)

### 2. Criar e ativar o ambiente virtual

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Configurar as variáveis de ambiente (`.env`)

Copie o arquivo de exemplo e preencha suas credenciais:

```powershell
Copy-Item .env.example .env
```

Campos do `.env`:

```env
# Microsoft AI Foundry
PROJECT_ENDPOINT="https://SEU-RECURSO.services.ai.azure.com/api/projects/SEU-PROJETO"
MODEL_DEPLOYMENT_NAME="gpt-4o"

# Spotify Developer Dashboard
SPOTIPY_CLIENT_ID="seu_client_id_do_spotify"
SPOTIPY_CLIENT_SECRET="seu_client_secret_do_spotify"
SPOTIPY_REDIRECT_URI="http://127.0.0.1:8888/callback"
```

> **Dica importante (Spotify Redirect URI):** No painel do Spotify Developer, cadastre exatamente `http://127.0.0.1:8888/callback`. O Spotify exige `127.0.0.1` (e não `localhost`) para redirecionamentos HTTP locais.

### 4. Autenticar no Azure CLI

```powershell
az login
```

---

## 🚀 Como Executar

### Opção A — Interface Web (Recomendado)

Inicie o servidor FastAPI com Uvicorn:

```powershell
uvicorn web_app:app --host 127.0.0.1 --port 8000 --reload
```

Depois, abra no navegador:

- **URL:** `http://127.0.0.1:8000`

Na interface web você pode:
1. Verificar na barra lateral se o **Microsoft Foundry** está pronto e clicar em **Conectar ao Spotify** (caso ainda não exista `.cache`).
2. Escolher uma sugestão pronta ou digitar o estilo de playlist desejado.
3. Acompanhar em tempo real cada música validada aparecendo na lista lateral **Faixas validadas**.
4. Clicar em **✓ Aprovar e Criar Playlist** (ou **🔒 Criar Privada**) assim que a proposta for exibida, ou pedir ajustes antes de salvar.

### Opção B — Modo Terminal (CLI)

Se preferir rodar direto no terminal:

```powershell
python spotify_agent.py
```

---

## 🔌 Endpoints da API Web (`web_app.py`)

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/` | Entrega a interface web (`static/index.html`). |
| `GET` | `/api/status` | Retorna o estado do agente no Foundry e da conexão OAuth no Spotify. |
| `POST` | `/api/spotify/connect` | Inicia o fluxo OAuth2 do Spotify e retorna a URL de autorização. |
| `POST` | `/api/spotify/exchange` | Permite colar manualmente a URL de callback/código para concluir o login. |
| `POST` | `/api/spotify/disconnect` | Remove o arquivo `.cache` local para trocar de conta Spotify. |
| `POST` | `/api/sessions` | Cria uma nova sessão de conversa (`AgentSession`). |
| `POST` | `/api/chat/stream` | Envia a mensagem do usuário e transmite eventos SSE (`session`, `tool_call`, `tool_result`, `delta`, `done`, `error`). |


## Se tudo der certo
Print da tela com exemplo da aplicação rodando.
![Print](printscreen.png)