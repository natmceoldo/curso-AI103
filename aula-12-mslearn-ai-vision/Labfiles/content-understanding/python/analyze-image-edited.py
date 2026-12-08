import base64
import json
import os
import requests
from dotenv import load_dotenv

def limpar_json_markdown(texto: str) -> str:
    limpo = texto.strip()

    if limpo.startswith("```"):
        linhas = limpo.splitlines()

        if linhas:
            linhas = linhas[1:]

        if linhas and linhas[-1].strip() == "```":
            linhas = linhas[:-1]

        limpo = "\n".join(linhas).strip()

    return limpo


def main():
    os.system("cls" if os.name == "nt" else "clear")

    load_dotenv()

    endpoint = os.getenv("ENDPOINT", "").strip()
    api_key = os.getenv("API_KEY", "").strip()
    model = os.getenv("MODEL_DEPLOYMENT", "gpt-4.1-mini").strip()

    if not endpoint or not api_key:
        print("Erro: preencha ENDPOINT e API_KEY no ficheiro .env e guarde-o.")
        return

    headers = {
        "Content-Type": "application/json",
        "api-key": api_key,
    }

    while True:
        file_no = input("\nChoose a file (1, 2, or 3), or anything else to exit: ").strip()

        if file_no not in ["1", "2", "3"]:
            print("Programa encerrado.")
            break

        file_path = f"images/image{file_no}.jpg"

        try:
            with open(file_path, "rb") as f:
                b64_image = base64.b64encode(f.read()).decode("utf-8")
        except FileNotFoundError:
            print(f"Erro: não encontrei o ficheiro '{file_path}'.")
            continue

        print(f"Analyzing with {model}...")
        print(f"  File: {file_path}\n")

        payload = {
            "model": model,
            "input": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": (
                                "Analise a imagem com atenção e responda APENAS em JSON válido "
                                "neste formato exato (não escreva nada antes ou depois do JSON):\n"
                                "{"
                                '"Description": "descrição detalhada e clara da imagem em 2 a 3 frases em português", '
                                '"Categoria": "categoria principal da imagem (ex.: animal selvagem, paisagem, objeto, pessoa, documento, cena urbana)", '
                                '"Ambiente": "local ou cenário aparente (ex.: savana, floresta, área externa, ambiente interno, estúdio)", '
                                '"Objetos_visiveis": ["item_1", "item_2", "item_3"], '
                                '"Texto_visivel": "texto, placa ou rótulo visível na imagem, ou \'Nenhum\' se não houver texto", '
                                '"Tags": ["tag1", "tag2", "tag3", "tag4", "tag5"]'
                                "}"
                            ),
                        },
                        {
                            "type": "input_image",
                            "image_url": f"data:image/jpeg;base64,{b64_image}",
                        },
                    ],
                }
            ],
        }

        try:
            response = requests.post(endpoint, headers=headers, json=payload, timeout=60)
        except requests.RequestException as erro_rede:
            print(f"Falha de rede ou ligação ao chamar a API: {erro_rede}")
            continue

        if not response.ok:
            print(f"Erro HTTP {response.status_code}: {response.text}")
            continue

        dados = response.json()

        try:
            texto_bruto = dados["output"][0]["content"][0]["text"]
            texto_limpo = limpar_json_markdown(texto_bruto)
            resultado = json.loads(texto_limpo)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as erro_leitura:
            print(f"Não foi possível interpretar a resposta da IA como JSON: {erro_leitura}")
            continue

        print(f"Description:\n{resultado.get('Description', 'Não informada')}\n")
        print(f"Categoria: {resultado.get('Categoria', 'Não informada')}")
        print(f"Ambiente: {resultado.get('Ambiente', 'Não informado')}")
        print(f"Texto visível: {resultado.get('Texto_visivel', 'Nenhum')}\n")

        objetos = resultado.get("Objetos_visiveis", [])
        print("Objetos visíveis:")
        if isinstance(objetos, list) and objetos:
            for item in objetos:
                print(f"  - {item}")
        else:
            print("  - Nenhum listado")

        tags = resultado.get("Tags", [])
        print("\nTags:")
        if isinstance(tags, list) and tags:
            for tag in tags:
                print(f"  - {tag}")
        else:
            print("  - Nenhuma gerada")


if __name__ == "__main__":
    main()