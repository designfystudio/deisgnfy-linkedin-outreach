"""
Gemini REST API client — uses requests only, no google-generativeai SDK needed.
Endpoint: https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent
"""
import requests
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import GEMINI_API_KEY, GEMINI_MODEL

_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"


def call_gemini(prompt: str) -> str:
    """Send a prompt to Gemini and return the text response. Raises on failure."""
    url = f"{_BASE_URL}/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    resp = requests.post(url, json=payload, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]
