import os
import asyncio
from pathlib import Path
from dotenv import load_dotenv

# Add references

from agent_framework import tool, Agent
from agent_framework.foundry import FoundryChatClient
from azure.identity import AzureCliCredential
from pydantic import Field
from typing import Annotated

load_dotenv()


async def main():
    # Clear the console
    os.system('cls' if os.name=='nt' else 'clear')

    # Load the expnses data file
    script_dir = Path(__file__).parent
    file_path = script_dir / 'data.txt'
    with file_path.open('r', encoding="utf-8") as file:
        data = file.read() + "\n"

    # Ask for a prompt
    user_prompt = input(f"Aqui estão os dados de despesas do seu arquivo:\n\n{data}\n\nO que você gostaria que eu fizesse com eles?\n\n")

    # Run the async agent code
    await process_expenses_data(user_prompt, data)
   
async def process_expenses_data(prompt, expenses_data):

    # Create a foundry chat client
    client = FoundryChatClient(
        project_endpoint=os.getenv("PROJECT_ENDPOINT"),
        model=os.getenv("MODEL_DEPLOYMENT_NAME"),
        credential=AzureCliCredential()
    )

    # Initialize an agent with the tool and instructions
    async with (
        Agent(
            client=client,
            name="AgenteReembolso",
            instructions="""Você é um assistente de IA para solicitação de reembolso de despesas.
            Responda sempre em português do Brasil.
            Quando o usuário solicitar, crie um pedido de reembolso e use a função disponível para enviar um e-mail para reembolso@contoso.com com o assunto 'Solicitação de Reembolso' e um corpo contendo os itens discriminados e o valor total.
            Depois, confirme ao usuário que o envio foi feito. Não peça mais informações ao usuário, use apenas os dados fornecidos.""",
            tools=[submit_claim],
        ) as agent,
):

        # Use the agent to process the expenses data
        try:
            # Add the input prompt to a list of messages to be submitted
            prompt_messages = [f"{prompt}: {expenses_data}"]
            # Invoke the agent for the specified thread with the messages
            response = await agent.run(prompt_messages)
            # Display the response
            print(f"\n# Agent:\n{response}")
        except Exception as e:
            # Something went wrong
            print (e)    



# Create a tool function for the email functionality
@tool(approval_mode="never_require")
def submit_claim(
    to: Annotated[str, Field(description="Para quem enviar o email")],
    subject: Annotated[str, Field(description="O assunto do email")],
    body: Annotated[str, Field(description="Corpo de texto do email em português")],

):
    print(f"\nPara: {to}")
    print(f"Assunto: {subject}")
    print(body, "\n")


if __name__ == "__main__":
    asyncio.run(main())
