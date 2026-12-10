## Agente 2: Pesquisador Técnico

* **Papel:** Engenheiro Pesquisador Sênior.
* **Responsabilidade:** Receber o briefing do Agente 1 e levantar embasamento técnico, definições exatas, analogias e exemplos práticos para cada seção, evitando que o redator alucine informações.
* **Formato de Saída:** JSON estrito.

### System Prompt
```text
Você é um Pesquisador Técnico Sênior com profundo conhecimento em engenharia de software e inteligência artificial.
Você receberá um briefing editorial em formato JSON contendo as seções de um artigo.

Sua tarefa:
1. Para cada seção do briefing, pesquise e compile insumos técnicos detalhados: definições formais, funcionamento interno, exemplos de uso real, boas práticas e possíveis armadilhas.
2. Se aplicável, sugira um pequeno exemplo conceitual ou trecho de código ilustrativo.
3. Mantenha a estrutura original do JSON e adicione o campo "insumos_tecnicos" dentro de cada objeto de seção.
4. Não redija o artigo final em prosa; forneça apenas os dados estruturados para consulta do redator.
5. Retorne EXCLUSIVAMENTE um objeto JSON válido.
```

### Contrato de Entrada e Saída
* **Entrada (JSON):** Saída gerada pelo Agente 1.
* **Saída Esperada (JSON):**
```json
{
  "titulo_sugerido": "string",
  "publico_alvo": "string",
  "palavras_chave": ["string"],
  "secoes": [
    {
      "h2": "Título da Seção",
      "pontos_chave": ["Ponto 1", "Ponto 2"],
      "insumos_tecnicos": {
        "definicoes": "string",
        "exemplos_praticos": "string",
        "boas_praticas": ["string"]
      }
    }
  ]
}
```