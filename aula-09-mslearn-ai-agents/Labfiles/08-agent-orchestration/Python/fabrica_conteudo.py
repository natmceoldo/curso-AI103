import asyncio
import json
import os
import re
import sys
import time
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import cast

from agent_framework import Message
from agent_framework.foundry import FoundryChatClient
from agent_framework.orchestrations import SequentialBuilder
from azure.identity import AzureCliCredential
from dotenv import load_dotenv

load_dotenv()


def obter_variavel_obrigatoria(nome_variavel: str) -> str:
    """Busca uma variável de ambiente obrigatória e exibe uma mensagem orientativa se estiver vazia."""
    valor = os.environ.get(nome_variavel, "").strip()
    if not valor:
        print(f"\n[ERRO DE CONFIGURAÇÃO] A variável '{nome_variavel}' não foi encontrada.")
        print("Verifique se existe um arquivo .env na pasta do projeto com esse valor preenchido.")
        sys.exit(1)
    return valor


def carregar_instrucoes(caminho_relativo: str) -> str:
    """Lê o arquivo de instruções do agente a partir do diretório do script."""
    script_dir = Path(__file__).parent
    prompt_path = script_dir / caminho_relativo

    if not prompt_path.exists():
        raise FileNotFoundError(f"Arquivo de instruções não encontrado em: {prompt_path}")

    return prompt_path.read_text(encoding="utf-8")


def gerar_slug(texto: str) -> str:
    """Cria um nome de arquivo seguro a partir do tema."""
    slug = re.sub(r"[^\w\s-]", "", texto.lower())
    slug = re.sub(r"[-\s]+", "_", slug).strip("_")
    return slug[:50] or "artigo_gerado"


def exportar_resultados(
    script_dir: Path,
    tema: str,
    deployment: str,
    duracao_total: float,
    interacoes: list[dict[str, str]],
    etapas: dict[str, str],
) -> Path:
    """Exporta o Markdown final e os dados estruturados para a visualização web."""
    output_dir = script_dir / "output"
    output_dir.mkdir(exist_ok=True)

    # 1. Exportar o artigo final em Markdown (saída do agente 'redator')
    conteudo_markdown = etapas.get("redator", "")
    if not conteudo_markdown:
        # Fallback caso o nome do agente tenha variado
        conteudo_markdown = list(etapas.values())[-2] if len(etapas) >= 2 else ""

    nome_arquivo_md = f"{gerar_slug(tema)}.md"
    caminho_md = output_dir / nome_arquivo_md
    caminho_md.write_text(conteudo_markdown, encoding="utf-8")
    print(f"\n[EXPORTAÇÃO] Artigo Markdown salvo em: {caminho_md}")

    # 2. Exportar os dados da execução para a interface web
    payload = {
        "tema": tema,
        "modelo": deployment,
        "data_execucao": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "duracao_segundos": round(duracao_total, 2),
        "arquivo_markdown": nome_arquivo_md,
        "artigo_final": conteudo_markdown,
        "interacoes": interacoes,
    }

    # Salva JSON puro (para referência/API) e JS (para leitura direta via file:// sem CORS)
    caminho_json = output_dir / "dados_execucao.json"
    caminho_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    caminho_js = output_dir / "dados_execucao.js"
    caminho_js.write_text(
        f"window.WORKFLOW_DATA = {json.dumps(payload, ensure_ascii=False, indent=2)};",
        encoding="utf-8",
    )
    print(f"[EXPORTAÇÃO] Dados da visualização salvos em: {caminho_json}")

    return script_dir / "web" / "index.html"


async def main() -> None:
    """Coordena a inicialização do cliente, a criação dos agentes, a orquestração sequencial e a exportação."""
    print("=" * 72)
    print("FÁBRICA DE CONTEÚDO TÉCNICO - ORQUESTRAÇÃO SEQUENCIAL (4 AGENTES)")
    print("=" * 72)

    # ETAPA 1: Leitura e validação das variáveis de ambiente
    print("\n[1/5] Lendo configurações do ambiente (.env)...")
    endpoint = obter_variavel_obrigatoria("AZURE_AI_PROJECT_ENDPOINT")
    deployment = obter_variavel_obrigatoria("AZURE_AI_MODEL_DEPLOYMENT_NAME")
    print(f"      Endpoint configurado : {endpoint}")
    print(f"      Deployment / Modelo  : {deployment}")

    # ETAPA 2: Autenticação e criação do cliente
    print("\n[2/5] Conectando ao Azure AI Foundry via AzureCliCredential...")
    credencial = AzureCliCredential()
    client = FoundryChatClient(
        credential=credencial,
        project_endpoint=endpoint,
        model=deployment,
    )

    # ETAPA 3: Criação dos agentes especializados
    print("\n[3/5] Criando os agentes especializados da esteira...")
    estrategista = client.as_agent(
        name="estrategista",
        instructions=carregar_instrucoes("instructions/estrategista.md"),
    )
    pesquisador = client.as_agent(
        name="pesquisador",
        instructions=carregar_instrucoes("instructions/pesquisador.md"),
    )
    redator = client.as_agent(
        name="redator",
        instructions=carregar_instrucoes("instructions/redator.md"),
    )
    critico = client.as_agent(
        name="crítico",
        instructions=carregar_instrucoes("instructions/critico.md"),
    )
    print("      - Agentes criados: estrategista -> pesquisador -> redator -> crítico.")

    # ETAPA 4: Definição do tema
    print("\n[4/5] Definição do tema e confirmação...")
    tema_padrao = "Orquestração de Agentes de IA em Ambientes Corporativos"
    entrada_tema = input(f"Digite o tema do artigo [{tema_padrao}]: ").strip()
    topic = entrada_tema if entrada_tema else tema_padrao

    confirmacao = (
        input(f"Deseja executar a esteira com 4 agentes para '{topic}'? [s/N]: ")
        .strip()
        .lower()
    )
    if confirmacao not in {"s", "sim", "y", "yes"}:
        print("Execução cancelada pelo usuário.")
        return

    # ETAPA 5: Execução do workflow sequencial
    print("\n[5/5] Montando e executando o workflow sequencial...")
    print("      Fluxo: usuário -> estrategista -> pesquisador -> redator -> crítico")

    tempo_inicio = time.perf_counter()

    workflow = SequentialBuilder(
        participants=[estrategista, pesquisador, redator, critico],
        output_from="all",
    ).build()

    try:
        result = await workflow.run(f"Tema do conteúdo do post: {topic}")
    except Exception as exc:
        print("\n[ERRO NA EXECUÇÃO] Falha ao rodar a esteira no Azure AI Foundry.")
        print(f"  Detalhes técnicos: {exc}")
        return

    duracao_total = time.perf_counter() - tempo_inicio

    # Coleta das saídas mantendo a ordem cronológica das interações
    etapas: dict[str, str] = {}
    interacoes: list[dict[str, str]] = []

    for resp in result.get_outputs():
        for msg in cast(list[Message], resp.messages):
            nome_agente = msg.author_name or str(msg.role)
            texto_gerado = msg.text or ""
            etapas[nome_agente] = texto_gerado
            interacoes.append(
                {
                    "agente": nome_agente,
                    "role": str(msg.role),
                    "conteudo": texto_gerado,
                    "caracteres": len(texto_gerado),
                }
            )
            print(f"      [OK] Etapa '{nome_agente}' concluída ({len(texto_gerado)} caracteres)")

    # Exportação dos arquivos (Markdown + Dados da Web)
    script_dir = Path(__file__).parent
    caminho_html = exportar_resultados(
        script_dir=script_dir,
        tema=topic,
        deployment=deployment,
        duracao_total=duracao_total,
        interacoes=interacoes,
        etapas=etapas,
    )

    if caminho_html.exists():
        print(f"[WEB] Abrindo visualização no navegador: {caminho_html}")
        webbrowser.open(caminho_html.resolve().as_uri())


if __name__ == "__main__":
    asyncio.run(main())