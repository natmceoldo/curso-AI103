import json
import os
import webbrowser
from pathlib import Path
from dotenv import load_dotenv
from openai import AzureOpenAI
from pypdf import PdfReader


def ler_pdfs_locais(pasta: Path) -> list[dict]:
    documentos = []
    for arquivo in sorted(pasta.glob("*.pdf")):
        print(f"[LEITURA] Extraindo páginas de '{arquivo.name}'...")
        leitor = PdfReader(str(arquivo))
        texto_completo = "\n".join(
            pagina.extract_text() or "" for pagina in leitor.pages
        ).strip()
        documentos.append(
            {
                "arquivo": arquivo.name,
                "paginas": len(leitor.pages),
                "texto": texto_completo[:12000],
            }
        )
    return documentos


def estruturar_com_foundry(client: AzureOpenAI, deployment: str, doc: dict) -> dict:
    print(f"[FOUNDRY AI] Estruturando tópicos de '{doc['arquivo']}'...")
    prompt = f"""
    Analise o material de estudo abaixo (curso AI-103) e retorne APENAS um JSON válido com as chaves:
- "titulo": título claro do assunto principal
- "resumo": resumo objetivo em 3 frases para revisão de prova
- "palavras_chave": lista com 5 termos técnicos importantes
- "questao_simulado": uma pergunta rápida estilo exame AI-103 baseada no texto
- "resposta_simulado": resposta curta e direta da pergunta

    Arquivo: {doc['arquivo']}
    Conteúdo:
    {doc['texto']}
    """
    resposta = client.chat.completions.create(
        model=deployment,
        messages=[
            {
                "role": "system",
                "content": "Você é um especialista técnico na certificação Microsoft AI-103. Responda apenas em JSON válido.",
            },
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.2,
    )
    dados = json.loads(resposta.choices[0].message.content)
    dados["arquivo"] = doc["arquivo"]
    dados["paginas"] = doc["paginas"]
    return dados


def gerar_portal_html(base: list[dict], destino: Path):
    dados_json = json.dumps(base, ensure_ascii=False)
    html = f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <title>Hub de Revisão AI-103</title>
  <style>
    body {{ font-family: 'Segoe UI', sans-serif; background: #0b1120; color: #f8fafc; margin: 0; padding: 2rem; }}
    .container {{ max-width: 1050px; margin: auto; }}
    h1 {{ color: #38bdf8; margin-bottom: 0.25rem; }}
    .sub {{ color: #94a3b8; margin-bottom: 1.5rem; }}
    #busca {{ width: 100%; padding: 0.9rem 1rem; border-radius: 10px; border: 1px solid #334155; background: #1e293b; color: #fff; font-size: 1rem; margin-bottom: 1.5rem; box-sizing: border-box; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 1.2rem; }}
    .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 1.3rem; display: flex; flex-direction: column; gap: 0.8rem; }}
    .meta {{ display: flex; justify-content: space-between; font-size: 0.82rem; color: #94a3b8; }}
    .tags {{ display: flex; flex-wrap: wrap; gap: 0.4rem; }}
    .tag {{ background: #0369a1; color: #e0f2fe; padding: 0.2rem 0.6rem; border-radius: 999px; font-size: 0.78rem; }}
    details {{ background: #0f172a; padding: 0.8rem; border-radius: 8px; border: 1px solid #334155; cursor: pointer; }}
    summary {{ font-weight: 600; color: #facc15; }}
  </style>
</head>
<body>
  <div class="container">
    <h1>📚 Hub de Revisão — Certificação AI-103</h1>
    <p class="sub">Extração estruturada (JSON) + Indexação de conhecimento gerada com Microsoft Foundry</p>
    <input type="text" id="busca" placeholder="Pesquisar por tema, palavra-chave ou arquivo (ex.: RAG, índice, visão, agente)...">
    <div class="grid" id="cards"></div>
  </div>

  <script>
    const base = {dados_json};

    function render(filtro = "") {{
      const q = filtro.trim().toLowerCase();
      const filtrados = base.filter(item =>
        item.titulo.toLowerCase().includes(q) ||
        item.resumo.toLowerCase().includes(q) ||
        item.arquivo.toLowerCase().includes(q) ||
        item.palavras_chave.some(t => t.toLowerCase().includes(q))
      );

      document.getElementById("cards").innerHTML = filtrados.map(item => `
        <div class="card">
          <div class="meta">
            <span>📄 ${{item.arquivo}}</span>
            <span>${{item.paginas}} pág(s)</span>
          </div>
          <h3 style="margin:0; color:#e0f2fe;">${{item.titulo}}</h3>
          <p style="margin:0; color:#cbd5e1; line-height:1.5;">${{item.resumo}}</p>
          <div class="tags">
            ${{item.palavras_chave.map(t => `<span class="tag">${{t}}</span>`).join("")}}
          </div>
          <details>
            <summary>🧠 Questão rápida de simulado</summary>
            <p style="margin:0.6rem 0 0.4rem;"><strong>P:</strong> ${{item.questao_simulado}}</p>
            <p style="margin:0; color:#86efac;"><strong>R:</strong> ${{item.resposta_simulado}}</p>
          </details>
        </div>
      `).join("");
    }}

    document.getElementById("busca").addEventListener("input", e => render(e.target.value));
    render();
  </script>
</body>
</html>"""
    destino.write_text(html, encoding="utf-8")


def main():
    load_dotenv()
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    key = os.getenv("AZURE_OPENAI_KEY")
    deployment = os.getenv("DEPLOYMENT_NAME", "gpt-4o")

    pasta_docs = Path("documentos")
    pasta_docs.mkdir(exist_ok=True)

    if not list(pasta_docs.glob("*.pdf")):
        print(f"[AVISO] Coloque seus PDFs dentro da pasta '{pasta_docs.resolve()}' e execute novamente.")
        return

    client = AzureOpenAI(
        azure_endpoint=endpoint,
        api_key=key,
        api_version="2024-10-21",
    )

    pdfs = ler_pdfs_locais(pasta_docs)
    base_estruturada = [estruturar_com_foundry(client, deployment, doc) for doc in pdfs]

    Path("base_conhecimento.json").write_text(
        json.dumps(base_estruturada, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    saida_html = Path("buscador_ai103.html")
    gerar_portal_html(base_estruturada, saida_html)
    print(f"[SUCESSO] Base JSON e portal abertos em '{saida_html.resolve()}'!")
    webbrowser.open(saida_html.resolve().as_uri())


if __name__ == "__main__":
    main()