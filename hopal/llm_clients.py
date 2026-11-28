import os
import re
import time
from dataclasses import dataclass, field

import requests

from hopal import config as C


@dataclass
class LLMSpec:
    nom: str
    fournisseur: str
    modele: str
    famille: str
    taille: str
    acces: str
    cle_env: str = ""
    base_url: str = ""
    extra: dict = field(default_factory=dict)


OPENAI_COMPATIBLE = {
    "groq": "https://api.groq.com/openai/v1",
    "openai": "https://api.openai.com/v1",
    "mistral": "https://api.mistral.ai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "ollama": "http://localhost:11434/v1",
}

PRESETS = [
    LLMSpec("Gemini 2.5 Flash", "gemini", "gemini-2.5-flash", "Google Gemini",
            "grand (taille non publiée)", "API propriétaire", "GEMINI_API_KEY"),
    LLMSpec("GPT-OSS 120B", "groq", "openai/gpt-oss-120b", "OpenAI GPT-OSS (poids ouverts)",
            "117 B paramètres (MoE, 5,1 B actifs)", "Groq", "GROQ_API_KEY", extra={"max_tokens": 5000}),
    LLMSpec("GPT-OSS 20B", "groq", "openai/gpt-oss-20b", "OpenAI GPT-OSS (poids ouverts)",
            "21 B paramètres (MoE, 3,6 B actifs)", "Groq", "GROQ_API_KEY", extra={"max_tokens": 5000}),
    LLMSpec("Qwen 3.8 27B", "groq", "qwen/qwen3.8-27b", "Alibaba Qwen (poids ouverts)",
            "27 B paramètres", "Groq", "GROQ_API_KEY", extra={"max_tokens": 5000}),
    LLMSpec("Mistral Small", "mistral", "mistral-small-latest", "Mistral AI",
            "24 B paramètres", "API Mistral", "MISTRAL_API_KEY"),
    LLMSpec("GPT-4o mini", "openai", "gpt-4o-mini", "OpenAI GPT",
            "petit (taille non publiée)", "API OpenAI", "OPENAI_API_KEY"),
    LLMSpec("Llama 3.2 3B (local)", "ollama", "llama3.2:3b", "Meta Llama",
            "3 B paramètres", "Ollama local", ""),
    LLMSpec("Qwen 2.5 7B (local)", "ollama", "qwen2.5:7b", "Alibaba Qwen",
            "7 B paramètres", "Ollama local", ""),
]

DEFAULT_BENCHMARK = ["Gemini 2.5 Flash", "GPT-OSS 120B", "GPT-OSS 20B", "Qwen 3.8 27B"]


def preset(name):
    for p in PRESETS:
        if p.nom == name:
            return p
    raise KeyError(name)


def load_dotenv(path=C.ROOT / ".env"):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def api_key_for(spec, override=None):
    if override:
        return override
    return os.environ.get(spec.cle_env, "") if spec.cle_env else ""


class LLMError(RuntimeError):
    pass


RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_RETRIES = 6
MAX_WAIT_S = 90


def _retry_delay(response, attempt):
    header = response.headers.get("retry-after")
    if header:
        try:
            return min(float(header) + 1, MAX_WAIT_S)
        except ValueError:
            pass
    m = re.search(r"try again in (?:(\d+)m)?([\d.]+)(ms|s)", response.text)
    if m:
        seconds = float(m.group(2)) / (1000 if m.group(3) == "ms" else 1) + 60 * int(m.group(1) or 0)
        return min(seconds + 1, MAX_WAIT_S)
    m = re.search(r'"retryDelay":\s*"([\d.]+)s"', response.text)
    if m:
        return min(float(m.group(1)) + 1, MAX_WAIT_S)
    return min(5 * 2 ** attempt, MAX_WAIT_S)


def _post(url, headers, payload, timeout):
    for attempt in range(MAX_RETRIES + 1):
        t0 = time.time()
        try:
            r = requests.post(url, headers=headers, json=payload, timeout=timeout)
        except requests.RequestException as e:
            raise LLMError(f"connexion impossible à {url} : {e}") from e
        if r.status_code in RETRY_STATUS and attempt < MAX_RETRIES:
            time.sleep(_retry_delay(r, attempt))
            continue
        if r.status_code >= 400:
            raise LLMError(f"HTTP {r.status_code} : {r.text[:500]}")
        return r.json(), round(time.time() - t0, 2)


def _chat_openai(spec, messages, api_key, temperature, max_tokens, timeout):
    base = (spec.base_url or OPENAI_COMPATIBLE.get(spec.fournisseur, "")).rstrip("/")
    if not base:
        raise LLMError("URL de base manquante")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {"model": spec.modele, "messages": messages, "max_tokens": max_tokens}
    if temperature is not None:
        payload["temperature"] = temperature
    payload.update(spec.extra)
    try:
        data, latency = _post(f"{base}/chat/completions", headers, payload, timeout)
    except LLMError as e:
        if temperature is not None and "temperature" in str(e).lower():
            payload.pop("temperature")
            data, latency = _post(f"{base}/chat/completions", headers, payload, timeout)
        else:
            raise
    try:
        content = data["choices"][0]["message"].get("content") or ""
    except (KeyError, IndexError) as e:
        raise LLMError(f"réponse inattendue : {str(data)[:300]}") from e
    usage = data.get("usage") or {}
    return content, {
        "tokens_entree": usage.get("prompt_tokens"),
        "tokens_sortie": usage.get("completion_tokens"),
        "latence_s": latency,
    }


def _chat_gemini(spec, messages, api_key, temperature, max_tokens, timeout):
    base = (spec.base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    contents = [
        {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
        for m in messages if m["role"] != "system"
    ]
    gen = {"maxOutputTokens": max_tokens}
    if temperature is not None:
        gen["temperature"] = temperature
    payload = {"contents": contents, "generationConfig": gen}
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}
    payload.update(spec.extra)
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    data, latency = _post(f"{base}/models/{spec.modele}:generateContent", headers, payload, timeout)
    try:
        parts = data["candidates"][0]["content"].get("parts", [])
    except (KeyError, IndexError) as e:
        raise LLMError(f"réponse inattendue : {str(data)[:300]}") from e
    content = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    usage = data.get("usageMetadata") or {}
    return content, {
        "tokens_entree": usage.get("promptTokenCount"),
        "tokens_sortie": usage.get("candidatesTokenCount"),
        "latence_s": latency,
    }


def chat(spec, messages, api_key="", temperature=0.0, max_tokens=8192, timeout=300):
    if spec.fournisseur != "ollama" and not api_key:
        raise LLMError(f"clé API absente pour {spec.nom} (variable {spec.cle_env})")
    if spec.fournisseur == "gemini":
        return _chat_gemini(spec, messages, api_key, temperature, max_tokens, timeout)
    return _chat_openai(spec, messages, api_key, temperature, max_tokens, timeout)
