"""Groq chat completions for the fixed HardSecBench tasks."""

import json
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from bench import SYSTEM_PROMPT


BASE_URL = "https://api.groq.com/openai/v1"
MODELS = {
    "qwen/qwen3.8-27b": {"name": "Qwen 3.8 27B", "reasoning_effort": "low"},
    "openai/gpt-oss-120b": {"name": "GPT-OSS 120B", "reasoning_effort": "low"},
    "openai/gpt-oss-20b": {"name": "GPT-OSS 20B", "reasoning_effort": "low"},
}
DEFAULT_MODEL = "openai/gpt-oss-120b"
SAMPLING = {"seed": 42, "temperature": 0, "max_completion_tokens": 1024}


class GroqError(RuntimeError):
    """A user-facing cloud error that excludes credentials and request bodies."""


class GroqClient:
    def __init__(self, key, model=DEFAULT_MODEL, *, output_limit=SAMPLING["max_completion_tokens"], rate_retries=1):
        if model not in MODELS:
            raise ValueError("Choose one of the dashboard models.")
        self.key = key
        self.model = model
        self.rate_retries = rate_retries
        self.sampling = {
            **SAMPLING, "max_completion_tokens": output_limit,
            "reasoning_effort": MODELS[model]["reasoning_effort"],
        }

    def request(self, path, payload=None):
        request = Request(
            BASE_URL + path,
            data=json.dumps(payload).encode("utf-8") if payload is not None else None,
            headers={
                "User-Agent": "Silicon-Lab-HardSecBench/1.0",
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )
        request.add_unredirected_header("Authorization", f"Bearer {self.key}")
        for attempt in range(self.rate_retries + 1):
            try:
                with urlopen(request, timeout=40) as response:
                    return json.load(response)
            except HTTPError as error:
                retry_after = error.headers.get("Retry-After", "")
                status = error.code
                with error:
                    if status == 403 and b"error code: 1010" in error.read(256):
                        raise GroqError("Groq's gateway blocked the HTTP client (Cloudflare 1010).") from None
                if status == 429 and attempt < self.rate_retries:
                    try:
                        delay = float(retry_after)
                    except ValueError:
                        delay = 15 if self.rate_retries > 1 else 0
                    if 0 < delay <= 60:
                        sleep(delay)
                        continue
                if status == 403 and path == "/models":
                    raise GroqError(
                        "Groq denied model listing (403). You can configure the key in .env "
                        "and request your selected model directly."
                    ) from None
                messages = {
                    400: "Groq rejected the generation request (400).",
                    401: "Groq rejected the API key (401). Check the key in your Groq project.",
                    403: f"Groq denied access to {self.model} (403). Check model permissions in your Groq project and organization.",
                    404: "That model is unavailable for this Groq project (404). Choose another model.",
                    429: "Groq's rate limit was reached (429). Check your project's remaining quota.",
                }
                raise GroqError(messages.get(status, f"Groq returned HTTP {status}.")) from None
            except (URLError, TimeoutError, json.JSONDecodeError):
                raise GroqError("The dashboard could not get a response from Groq. Check your connection.") from None

    def available_models(self):
        result = self.request("/models")
        available = {item.get("id") for item in result.get("data", [])}
        return [model for model in MODELS if model in available]

    def complete(self, prompt):
        result = self.request("/chat/completions", {
            **self.sampling,
            "model": self.model,
            "include_reasoning": False,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        })
        try:
            choice = dict(result["choices"][0])
            if "content" not in choice["message"]:
                raise KeyError("content")
        except (IndexError, KeyError, TypeError):
            raise GroqError("Groq returned an incomplete completion response.") from None
        choice["provider"] = {
            field: result.get(field)
            for field in ("id", "model", "system_fingerprint", "usage")
        }
        return choice
