import os
from pathlib import Path
import json

# Add references
from dotenv import load_dotenv
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI
import requests
import base64

def main():
    os.system("cls" if os.name == "nt" else "clear")

    try:
        # 1. Carrega as variáveis do arquivo .env
        load_dotenv()
        endpoint = os.getenv("FLUX_ENDPOINT", "").strip().rstrip("/")
        deployment = os.getenv("FLUX_MODEL_DEPLOYMENT", "").strip()

        if not endpoint or not deployment:
            print("Erro: Preencha FLUX_ENDPOINT e FLUX_MODEL_DEPLOYMENT no arquivo"
                " .env antes de rodar.")
            return
        
        output_dir = Path(__file__).parent / "images"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        pegar_token = get_bearer_token_provider(
            DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default"
        )
        
        # validar a url, aqui está usando flux-2-flex
        url = f"{endpoint}/providers/blackforestlabs/v1/flux-2-flex?api-version=preview"
        
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {pegar_token()}"
            }
                
        image_count = 0
        
        while True:
            prompt = input("\nDescreva a imagem (ou digite 'quit' para sair): ").strip()
            if prompt.lower() == 'quit':
                 break
            if not prompt:
                 continue
            print("\nGerando imagem, aguarde...")
            corpo = {
                "model": deployment,
                "prompt": prompt,
                "num_images": 1,
                "width": 1024,
                "height": 1024,
                "output_format": "png"
                }
            response = requests.post(url, headers=headers, json=corpo, timeout=90)

            if not response.ok:
                print(f"Erro HTTP {response.status_code}: {response.text}")
                continue

            dados = response.json()

            # O formato da resposta não é descrito na documentação: tentamos os mais comuns
            if dados.get("data") and "b64_json" in dados["data"][0]:
                imagem_b64 = dados["data"][0]["b64_json"]
            elif "image" in dados:
                imagem_b64 = dados["image"]
            else:
                raise SystemExit(
                    f"Formato inesperado. Chaves recebidas: {list(dados.keys())}"
                )

            # Decodifica o Base64 para bytes reais de imagem
            image_bytes = base64.b64decode(imagem_b64)

            # Define o nome e caminho dentro da pasta 'images'
            image_count += 1
            file_path = output_dir / f"image_{image_count}.png"

            with open(file_path, "wb") as f:
                f.write(image_bytes)

            print(f"Sucesso! Imagem salva em: {file_path}")

    except Exception as ex:
        print(f"Ocorreu um erro: {ex}")


if __name__ == "__main__":
    main()
