# Importa Path para manipular pastas e caminhos de arquivos de forma multiplataforma
from pathlib import Path

# Importa o tamanho padrão de página A4 (210mm x 297mm)
from reportlab.lib.pagesizes import A4

# Importa a unidade de medida em centímetros (cm) para facilitar o posicionamento
from reportlab.lib.units import cm

# Importa a classe Canvas, responsável por desenhar textos e elementos no PDF
from reportlab.pdfgen import canvas


# Define a função que cria um arquivo PDF estruturado a partir de título, subtítulo e seções
def criar_pdf(caminho: Path, titulo: str, subtitulo: str, secoes: list[tuple[str, list[str]]]):
    # Cria o objeto PDF apontando para o caminho de destino e definindo o formato A4
    c = canvas.Canvas(str(caminho), pagesize=A4)

    # Obtém a largura e a altura total da página A4 em pontos
    largura, altura = A4

    # Define a posição vertical inicial (y) a 2,2 cm abaixo da borda superior da página
    y = altura - 2.2 * cm

    # Define a fonte em negrito e tamanho 16 para o título principal do documento
    c.setFont("Helvetica-Bold", 16)

    # Escreve o título principal na posição horizontal 2 cm e na altura atual y
    c.drawString(2 * cm, y, titulo)

    # Desce o cursor vertical em 0,7 cm para a próxima linha
    y -= 0.7 * cm

    # Define a fonte em itálico e tamanho 10 para o subtítulo
    c.setFont("Helvetica-Oblique", 10)

    # Escreve o subtítulo logo abaixo do título principal
    c.drawString(2 * cm, y, subtitulo)

    # Desce o cursor vertical em 1,0 cm antes de começar as seções de conteúdo
    y -= 1.0 * cm

    # Percorre cada seção (cada item é uma tupla contendo o título da seção e sua lista de tópicos)
    for titulo_secao, linhas in secoes:
        # Verifica se o espaço restante na página é menor que 3,5 cm
        if y < 3.5 * cm:
            # Finaliza a página atual e cria uma nova página em branco
            c.showPage()
            # Reposiciona o cursor vertical no topo da nova página
            y = altura - 2.2 * cm

        # Define a fonte em negrito e tamanho 12 para o cabeçalho da seção
        c.setFont("Helvetica-Bold", 12)

        # Escreve o título da seção atual no PDF
        c.drawString(2 * cm, y, titulo_secao)

        # Desce o cursor vertical em 0,6 cm para iniciar os itens da seção
        y -= 0.6 * cm

        # Define a fonte normal e tamanho 10 para os tópicos da seção
        c.setFont("Helvetica", 10)

        # Percorre cada frase/tópico dentro da lista de linhas da seção
        for linha in linhas:
            # Verifica se o cursor está muito próximo da margem inferior (menos de 2,5 cm)
            if y < 2.5 * cm:
                # Quebra para uma nova página para o texto não cortar
                c.showPage()
                # Reinicia a posição vertical no topo da nova página
                y = altura - 2.2 * cm
                # Reaplica a fonte normal tamanho 10 na nova página
                c.setFont("Helvetica", 10)

            # Escreve o tópico com um marcador (•) levemente recuado à direita (2,3 cm)
            c.drawString(2.3 * cm, y, f"• {linha}")

            # Desce o cursor vertical em 0,55 cm para o próximo tópico
            y -= 0.55 * cm

        # Adiciona um espaçamento extra de 0,4 cm ao terminar todos os tópicos da seção
        y -= 0.4 * cm

    # Salva e fecha o arquivo PDF gerado no disco
    c.save()


# Função principal que organiza os conteúdos e dispara a geração dos dois PDFs
def main():
    # Define o objeto representando a pasta "documentos"
    pasta = Path("documentos")

    # Cria a pasta "documentos" caso ela ainda não exista (exist_ok=True evita erro se já existir)
    pasta.mkdir(exist_ok=True)

    # Lista de seções e tópicos que vão compor o primeiro PDF (conteúdo da Aula 14)
    secoes_aula14 = [
        (
            "1. Azure AI Content Understanding",
            [
                "Unifica extração multimodal (texto, imagem, áudio e vídeo) em saída JSON.",
                "Utiliza analisadores baseados em esquemas (schema) definidos pelo desenvolvedor.",
                "Retorna campos estruturados acompanhados de pontuação de confiança (confidence).",
                "Ideal para padronizar entradas não estruturadas sem treinar modelos do zero.",
            ],
        ),
        (
            "2. Azure AI Document Intelligence",
            [
                "Especializado em OCR e análise estrutural de documentos (PDFs, imagens, formulários).",
                "Modelos prebuilt: prebuilt-read (OCR geral), prebuilt-layout (tabelas/estrutura),",
                "prebuilt-invoice (faturas), prebuilt-receipt (recibos) e prebuilt-idDocument (RG/CNH).",
                "Modelos customizados (Custom Template e Custom Neural) atendem layouts próprios.",
            ],
        ),
        (
            "3. Azure AI Search e Pipeline RAG",
            [
                "Indexa conteúdo extraído para busca lexical (BM25), vetorial e híbrida.",
                "Atributos de campo no SearchIndex: key (identificador), searchable (texto completo),",
                "filterable (filtros exatos), sortable (ordenação) e facetable (agrupamento).",
                "Skillsets de enriquecimento com IA aplicam OCR e extração de entidades na ingestão.",
            ],
        ),
    ]

    # Lista de seções e tópicos que vão compor o segundo PDF (revisão geral para o simulado)
    secoes_revisao = [
        (
            "1. Planejamento, Segurança e Governança no Microsoft Foundry",
            [
                "Controle de acesso baseado em função (RBAC) com identidades gerenciadas (Entra ID).",
                "Proteção contra injeção de prompt e conteúdo nocivo via Azure AI Content Safety.",
                "Redes virtuais (VNet) e Private Endpoints para isolar tráfego de inferência.",
                "Monitoramento de latência, consumo de tokens e avaliação de qualidade das respostas.",
            ],
        ),
        (
            "2. Agentes, Ferramentas e Orquestração",
            [
                "Function Calling permite ao modelo acionar APIs externas e código local sob demanda.",
                "File Search e Code Interpreter ampliam capacidades nativas de análise de arquivos.",
                "MCP (Model Context Protocol) padroniza a conexão entre agentes e fontes de dados.",
                "Arquiteturas multiagente dividem tarefas complexas entre especialistas coordenados.",
            ],
        ),
        (
            "3. Otimização de Modelos e Visão / Fala",
            [
                "Prompt Engineering, RAG (Grounding com dados próprios) e Fine-Tuning (ajuste fino).",
                "Regra de prova: use RAG para conhecimento dinâmico e Fine-Tuning para estilo/formato.",
                "Azure AI Vision: análise de imagem, detecção de objetos e OCR de alta precisão.",
                "Azure AI Speech: Speech-to-Text, Text-to-Speech, tradução em tempo real e Voice Live.",
            ],
        ),
    ]

    # Monta o caminho completo do primeiro arquivo PDF dentro da pasta "documentos"
    pdf1 = pasta / "01_AI103_Extracao_Informacao_Aula14.pdf"

    # Monta o caminho completo do segundo arquivo PDF dentro da pasta "documentos"
    pdf2 = pasta / "02_AI103_Guia_Revisao_Simulado.pdf"

    # Chama a função para criar o primeiro PDF com os dados da Aula 14
    criar_pdf(
        pdf1,
        "AI-103 — Aula 14: Extração de Informação e Busca",
        "Resumo técnico: Content Understanding, Document Intelligence e AI Search",
        secoes_aula14,
    )

    # Chama a função para criar o segundo PDF com o guia de revisão geral
    criar_pdf(
        pdf2,
        "AI-103 — Guia Rápido de Revisão para o Simulado",
        "Principais conceitos cobrados no exame Designing and Implementing an Azure AI Solution",
        secoes_revisao,
    )

    # Exibe no terminal o caminho absoluto da pasta onde os arquivos foram salvos
    print(f"[OK] PDFs gerados com sucesso em '{pasta.resolve()}':")

    # Exibe o nome do primeiro arquivo criado
    print(f" - {pdf1.name}")

    # Exibe o nome do segundo arquivo criado
    print(f" - {pdf2.name}")


# Garante que a função main() só seja executada quando este script for rodado diretamente
if __name__ == "__main__":
    main()