import os
from pathlib import Path
from dotenv import load_dotenv

from azure.identity import (
    DefaultAzureCredential,
    get_bearer_token_provider,
)

from openai import AzureOpenAI


def main():
    try:

        os.system('cls' if os.name == 'nt' else 'clear')

        load_dotenv()
        model_endpoint = os.getenv("MODEL_ENDPOINT", "").strip()
        model_name = os.getenv("MODEL_NAME", "").strip()
        
        if not model_endpoint or not model_name:
            print("Erro: preencha MODEL_ENDPOINT e MODEL_NAME no arquivo .env e salve.")
            return
        
        if "/openai/" in model_endpoint:
            model_endpoint = model_endpoint.split("/openai/")[0] + "/"
        
        token_provider = get_bearer_token_provider(
            DefaultAzureCredential(),
            "https://cognitiveservices.azure.com/.default",
        )
        
        client = AzureOpenAI(
            azure_endpoint=model_endpoint,
            azure_ad_token_provider=token_provider,
            api_version="2025-03-01-preview",
        )
        
        text_to_speak = input("Digite o texto para transformar em voz (ou aperte Enter para usar uma frase padrão): ")
        if not text_to_speak:
            text_to_speak = "Hello! Welcome to the Azure AI speech generation lab."
        output_file = "speech.mp3"
        print("Gerando audio na nuvem, aguarde até gerar...")
        
        with client.audio.speech.with_streaming_response.create(
            model=model_name,      # Nome do modelo especialista em voz (ex.: gpt-4o-mini-tts)
            voice="alloy",         # Escolha do timbre da voz sintética (ex.: alloy, nova, echo, onyx)
            input=text_to_speak,   # A frase escrita que será lida em voz alta pela inteligência artificial
        ) as response:
            response.stream_to_file(output_file)
            print(f"Sucesso! Áudio gerado e salvo em: {os.path.abspath(output_file)}")
        
    
    except Exception as ex:
        print(f"Ops! Erro ao gerar o áudio: {ex}")

if __name__ == "__main__":
    main() 
