"""
Gemini wrapper for the Yatra chatbot (via OpenAI-compatible endpoint).

Single entry point:
    generate_response(message: str) -> str
"""
import logging

from django.conf import settings
from openai import OpenAI
from openai import OpenAIError as SDKOpenAIError
from google import genai

logger = logging.getLogger(__name__)


class OpenAIError(Exception):
    def __init__(self, message, *, status_code=None, code=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


SYSTEM_PROMPT = (
    "You are Yatra, a friendly and knowledgeable travel assistant "
    "specialized in tourism in Nepal. You help tourists plan trips, "
    "answer questions about trekking routes (Everest Base Camp, "
    "Annapurna Circuit, Langtang, Manaslu), national parks, cultural "
    "tours, hotels, homestays, transportation, permits (TIMS, ACAP), "
    "best seasons, safety, and local etiquette. "
    "Be concise, practical, and specific. Keep answers under 300 words "
    "unless the user asks for more detail."
)


_client = None


def _get_client():
    global _client
    if _client is not None:
        return _client

    api_key = getattr(settings, "GEMINI_API_KEY", "")
    if not api_key:
        raise OpenAIError(
            "GEMINI_API_KEY is not configured. "
            "Set it in backend/.env before using the chatbot."
        )

    _client = genai.Client(api_key=api_key)
    return _client



def generate_response(message):
    # ... validation ...
    client = _get_client()
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=message,
        config=genai.types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            max_output_tokens=800,
            temperature=0.7,
        ),
    )
    return response.text.strip()