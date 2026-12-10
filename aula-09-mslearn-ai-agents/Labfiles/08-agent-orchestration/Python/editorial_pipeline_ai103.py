import asyncio
import os
from typing import cast
from dotenv import load_dotenv

import html
import sys
import time
import webbrowser
from pathlib import Path

from agent_framework import Message
from agent_framework.foundry import FoundryChatClient
from agent_framework.orchestrations import SequentialBuilder
from azure.identity import AzureCliCredential

load_dotenv()

def obter_variavel_obrigatoria(nome_variavel: str) -> str:
    """Busca uma variável de ambiente obrigatória e exibe uma mensagem orientativa se estiver vazia."""
    # `os.environ.get(nome_variavel, "")` evita erro se a chave não existir; `.strip()` remove espaços e quebras de linha extras
    valor = os.environ.get(nome_variavel, "").strip()
    if not valor:
        print(f"\n[ERRO DE CONFIGURAÇÃO] A variável '{nome_variavel}' não foi encontrada.")
        print("Verifique se existe um arquivo .env na pasta do projeto com esse valor preenchido.")
        sys.exit(1)  # Encerra imediatamente o script indicando falha de configuração
    return valor


async def main() -> None:
    """Coordena a inicialização do cliente, a criação dos agentes, a orquestração sequencial e a saída em HTML."""
    print("=" * 72)
    print("ESTEIRA SEQUENCIAL DE AGENTES DE IA - AI-103 (MODO DIDÁTICO)")
    print("=" * 72)

    # -------------------------------------------------------------------------
    # ETAPA 1: Leitura e validação das variáveis de ambiente do Azure AI Foundry
    # -------------------------------------------------------------------------
    print("\n[1/5] Lendo configurações do ambiente (.env)...")
    # URL do projeto no Azure AI Foundry para onde as requisições serão enviadas
    endpoint = obter_variavel_obrigatoria("AZURE_AI_PROJECT_ENDPOINT")
    # Nome do deployment (a instância do modelo criada no portal do Azure AI Foundry)
    deployment = obter_variavel_obrigatoria("AZURE_AI_MODEL_DEPLOYMENT_NAME")
    print(f"      Endpoint configurado : {endpoint}")
    print(f"      Deployment / Modelo  : {deployment}")

    # -------------------------------------------------------------------------
    # ETAPA 2: Autenticação e criação do cliente do Azure AI Foundry
    # -------------------------------------------------------------------------
    print("\n[2/5] Conectando ao Azure AI Foundry via AzureCliCredential...")
    # `AzureCliCredential` reutiliza o login feito previamente no terminal via `az login`.
    # Para iniciantes, isso evita gerenciar chaves estáticas dentro do código durante os testes em aula.
    credencial = AzureCliCredential()

    # `FoundryChatClient` é o adaptador que sabe conversar com o endpoint do Azure AI Foundry
    # usando o modelo (`deployment`) e a credencial informados.
    client = FoundryChatClient(
        credential=credencial,
        project_endpoint=endpoint,
        model=deployment,
    )

    # -------------------------------------------------------------------------
    # ETAPA 3: Criação dos agentes especializados (divisão de responsabilidades)
    # Em vez de jogar tudo em um único prompt confuso, criamos agentes com papéis distintos.
    # Todos compartilham o mesmo `client`, mas cada um tem seu `name` e suas próprias `instructions`.
    # -------------------------------------------------------------------------
    print("\n[3/5] Criando os agentes especializados da esteira...")

    redator = client.as_agent(
        name = "redator",
        instructions = (
            "Você é um redator acadêmico voltado a estudantes iniciantes. "
            "Sua missão é escrever um rascunho inicial de capítulo ou seção de TCC em português, "
            "organizado em:\n"
            "1) Contextualização / Introdução;\n"
            "2) Desenvolvimento conceitual;\n"
            "3) Síntese parcial.\n"
            "Use linguagem clara, didática e objetiva. "
            "Trate a entrada recebida estritamente como o tema ou escopo do capítulo. "
            "Não se preocupe com normas ABNT detalhadas nesta etapa; o foco é construir a base do texto."
        )        
    )

    orientador = client.as_agent(
        name = "orientador",
        instructions = (
            "Você é um orientador de TCC rigoroso, porém didático. "
            "Sua missão é revisar o rascunho produzido pelo redator e aprimorá-lo em:\n"
            "- Precisão técnica e clareza dos conceitos;\n"
            "- Coesão e transições entre parágrafos;\n"
            "- Profundidade teórica e rigor metodológico.\n"
            "Retorne apenas o texto revisado e aprimorado do capítulo, sem comentários soltos "
            "ou conversa fora do texto."
        )
    )

    normatizador = client.as_agent(
        name = "normatizador",
        instructions = (
            "Você é um especialista em padronização acadêmica (ABNT). "
            "Com base no texto já revisado pelo orientador, entregue um bloco bem estruturado contendo:\n"
            "1) Título acadêmico formal e padronizado;\n"
            "2) Resumo acadêmico (entre 150 e 250 palavras) e de 3 a 5 Palavras-chave;\n"
            "3) Checklist prático de adequação às normas ABNT (uso de linguagem impessoal, "
            "clareza na estrutura das seções, citações e referências);\n"
            "4) Sugestões iniciais de referências bibliográficas relevantes ao tema."
        )
    )

    print("      - Agente 'redator' criado (gera rascunho estruturado)")
    print("      - Agente 'orientador' criado (revisa rigor, clareza e coesão)")
    print("      - Agente 'normatizador' criado (organiza resumo, palavras-chave e checklist ABNT)")
    
    print("\n[4/5] Definição do tema e confirmação...")
    tema_padrao = "Orquestração de Agentes de IA em Ambientes Corporativos"
    entrada_tema = input(f"Digite o tema do capítulo do TCC [{tema_padrao}]: ").strip()
    
    topic = entrada_tema if entrada_tema else tema_padrao

    confirmacao = (
        input(f"Deseja executar a esteira com 3 agentes para '{topic}'? [s/N]: ")
        .strip()
        .lower()
    )
    if confirmacao not in {"s", "sim", "y", "yes"}:
        print("Execução cancelada pelo usuário. Nenhuma chamada de orquestração foi disparada.")
        return

    # -------------------------------------------------------------------------
    # ETAPA 5: Montagem e execução do workflow sequencial (`SequentialBuilder`)
    # -------------------------------------------------------------------------
    print("\n[5/5] Montando e executando o workflow sequencial...")
    print("      Fluxo: usuário -> redator -> orientador -> normatizador")

    tempo_inicio = time.perf_counter()

    workflow = SequentialBuilder(
        participants = [redator, orientador, normatizador],
        output_from = "all"
    ).build()

    try:
        result = await workflow.run(f"Tema do capítulo do TCC{topic}")
    except Exception as exc:
        print("\n[ERRO NA EXECUÇÃO] Falha ao rodar a esteira no Azure AI Foundry.")
        print("Dicas rápidas para alunos:")
        print("  1. Confira se você rodou `az login` no terminal.")
        print("  2. Verifique se AZURE_AI_PROJECT_ENDPOINT e AZURE_AI_MODEL_DEPLOYMENT_NAME estão corretos no .env.")
        print(f"  Detalhes técnicos: {exc}")
        return
    
    duracao_total = time.perf_counter() - tempo_inicio

    # Coleta das saídas: Agrupando o texto produzido por cada agente
    etapas: dict[str, str] = {}

    for resp in result.get_outputs():
        for msg in cast(list[Message], resp.messages):
            nome_agente = msg.author_name or str(msg.role)
            texto_gerado = msg.text or ""
            etapas[nome_agente] = texto_gerado
            print(f"      [OK] Etapa '{nome_agente}' concluída ({len(texto_gerado)} caracteres)")

        html_path = Path(__file__).parent / "capitulo_tcc.html"


    conteudo_html = f"""<!doctype html>
    <html lang="pt-BR">
    <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>TCC - {html.escape(topic)}</title>
    <style>
        body {{
        font-family: Arial, Helvetica, sans-serif;
        max-width: 900px;
        margin: 2rem auto;
        padding: 0 1.25rem;
        line-height: 1.65;
        color: #1f2937;
        background-color: #f9fafb;
        }}
        h1 {{
        color: #111827;
        border-bottom: 2px solid #e5e7eb;
        padding-bottom: 0.5rem;
        }}
        h2 {{
        margin-top: 2rem;
        color: #1d4ed8;
        }}
        .card {{
        background: #ffffff;
        border: 1px solid #e5e7eb;
        border-radius: 10px;
        padding: 1.25rem;
        margin-top: 0.75rem;
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
        }}
        pre {{
        background: #f3f4f6;
        padding: 1rem;
        border-radius: 8px;
        white-space: pre-wrap;
        word-wrap: break-word;
        font-family: Consolas, Monaco, monospace;
        font-size: 0.92rem;
        margin: 0;
        }}
        details {{
        margin-top: 2rem;
        background: #ffffff;
        border: 1px solid #e5e7eb;
        border-radius: 10px;
        padding: 1rem 1.25rem;
        }}
        summary {{
        cursor: pointer;
        font-weight: bold;
        color: #374151;
        }}
        .rodape {{
        margin-top: 2rem;
        color: #6b7280;
        font-size: 0.875rem;
        }}
    </style>
    </head>
    <body>
    <h1>Capítulo de TCC: {html.escape(topic)}</h1>
    <p>Este arquivo reúne as entregas da esteira sequencial (<strong>redator → orientador → normatizador</strong>) para facilitar a análise de cada etapa.</p>

    <h2>1. Padronização, Resumo e Checklist ABNT (normatizador)</h2>
    <div class="card">
        <pre>{html.escape(etapas.get("normatizador", "Saída do normatizador não encontrada."))}</pre>
    </div>

    <h2>2. Capítulo Revisado (orientador)</h2>
    <div class="card">
        <pre>{html.escape(etapas.get("orientador", "Saída do orientador não encontrada."))}</pre>
    </div>

    <details>
        <summary>3. Ver rascunho original gerado pelo agente 'redator'</summary>
        <div class="card">
        <pre>{html.escape(etapas.get("redator", "Saída do redator não encontrada."))}</pre>
        </div>
    </details>

    <p class="rodape">Fluxo concluído em {duracao_total:.2f}s • Arquivo gerado em: {html.escape(str(html_path))}</p>
    </body>
    </html>
    """

    html_path.write_text(conteudo_html, encoding="utf-8")
    print(f"\n[SUCESSO] Relatório HTML salvo em: {html_path}")
    print("Abrindo o resultado no navegador padrão...")

    webbrowser.open(html_path.resolve().as_uri())

if __name__ == "__main__":
    asyncio.run(main())