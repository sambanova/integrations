import os

from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm

from .sub_agents import coder_agent

# LiteLLM's openai/ provider sends the request to api.openai.com whenever api_base is empty, and falls back to
# OPENAI_API_KEY whenever api_key is empty. compose.yml passes an unset variable on as an empty string, so every
# SambaNova setting is resolved here: a default where one is safe, an error where it is not. The SambaNova key must
# never be sent to OpenAI.
SAMBANOVA_BASE_URL = 'https://api.sambanova.ai/v1'
DEFAULT_MODEL = 'MiniMax-M3.1-Flash'


def require_env(name: str) -> str:
    value = os.environ.get(name, '').strip()
    if not value:
        raise RuntimeError(f'{name} is not set. Copy .env.example to .env and add your SambaNova API key.')
    return value


root_agent = Agent(
    model=LiteLlm(
        model=f"openai/{os.environ.get('SAMBANOVA_CHAT_MODEL', '').strip() or DEFAULT_MODEL}",
        api_base=os.environ.get('SAMBANOVA_BASE_URL', '').strip() or SAMBANOVA_BASE_URL,
        api_key=require_env('SAMBANOVA_API_KEY'),
        temperature=0.0,
    ),
    name=os.environ.get('SAMBANOVA_AGENT_NAME'),
    description=os.environ.get('SAMBANOVA_AGENT_DESCRIPTION'),
    instruction=os.environ.get('SAMBANOVA_AGENT_INSTRUCTION'),
    sub_agents=[coder_agent],
)
