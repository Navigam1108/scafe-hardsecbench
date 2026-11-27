"""NVIDIA NIM chat completions for defensive RTL repair."""

from copy import deepcopy
from time import monotonic

from bench import SYSTEM_PROMPT


NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
NEMOTRON = "nvidia/nemotron-3-ultra-550b-a55b"
MINIMAX = "minimaxai/minimax-m3.1-flash"
MISTRAL = "mistralai/mistral-large-4-1t-a52b"
NVIDIA_MODELS = {
    NEMOTRON: {
        "label": "Nemotron 3 Ultra 550B",
        "sampling": {
            "temperature": 1.0,
            "top_p": 0.95,
            "max_tokens": 16384,
            "stream": True,
            "extra_body": {
                "chat_template_kwargs": {
                    "enable_thinking": True,
                    "force_nonempty_content": True,
                },
            },
        },
    },
    MINIMAX: {
        "label": "MiniMax M3.1 Flash",
        "sampling": {
            "temperature": 1,
            "top_p": 0.95,
            "max_tokens": 16384,
            "seed": 0,
            "stream": True,
        },
    },
    MISTRAL: {
        "label": "Mistral Large 4",
        "sampling": {
            "temperature": 0.5,
            "top_p": 1,
            "max_tokens": 4096,
            "frequency_penalty": 0,
            "presence_penalty": 0,
            "reasoning_effort": "high",
            "stream": False,
        },
    },
}


class NvidiaError(RuntimeError):
    """An NVIDIA API error that can be shown without exposing request details."""


def response_metadata(response):
    return {
        "id": response.id,
        "model": response.model,
        "system_fingerprint": response.system_fingerprint,
        "usage": response.usage.model_dump() if response.usage is not None else None,
    }


class NvidiaClient:
    provider = "nvidia"

    def __init__(self, key, model=NEMOTRON, *, stream_responses=False):
        if model not in NVIDIA_MODELS:
            raise ValueError("Choose a supported NVIDIA review model.")
        try:
            from openai import OpenAI
        except ImportError:
            raise NvidiaError("Install the OpenAI Python client with python -m pip install openai.") from None

        self.model = model
        self.sampling = deepcopy(NVIDIA_MODELS[model]["sampling"])
        self.streaming = stream_responses or self.sampling["stream"]
        self.client = OpenAI(
            base_url=NVIDIA_BASE_URL, api_key=key, timeout=120.0 if self.streaming else 300.0,
            max_retries=1,
        )

    def read_stream(self, response):
        content = []
        finish_reason = None
        record = {}
        last_token = started = monotonic()
        with response as stream:
            for chunk in stream:
                now = monotonic()
                if now - started > 1200 or now - last_token > 120:
                    raise NvidiaError("The NVIDIA stream exceeded its response deadline.")
                if not record:
                    record = response_metadata(chunk)
                if chunk.usage is not None:
                    record["usage"] = chunk.usage.model_dump()
                if chunk.choices:
                    choice = chunk.choices[0]
                    if choice.delta.content or getattr(choice.delta, "reasoning_content", None):
                        last_token = now
                    if choice.delta.content is not None:
                        content.append(choice.delta.content)
                    finish_reason = choice.finish_reason or finish_reason
        return "".join(content), finish_reason, record

    def complete(self, prompt):
        from httpx import TransportError
        from openai import APIConnectionError, APIError, APIStatusError

        try:
            response = self.client.chat.completions.create(
                model=self.model, **{**self.sampling, "stream": self.streaming},
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
            )
            if self.streaming:
                content, finish_reason, record = self.read_stream(response)
            elif not response.choices:
                raise NvidiaError("NVIDIA returned no completion choices.")
            else:
                choice = response.choices[0]
                content = choice.message.content or ""
                finish_reason = choice.finish_reason
                record = response_metadata(response)
        except APIStatusError as error:
            messages = {
                400: "NVIDIA rejected the generation request (400).",
                401: "NVIDIA rejected the API key (401). Check NVIDIA_API_KEY in .env.",
                402: "NVIDIA reported insufficient credits (402).",
                403: f"NVIDIA denied access to {self.model} (403).",
                404: f"The NVIDIA endpoint did not find {self.model} (404).",
                422: "NVIDIA rejected the generation settings (422).",
                429: "NVIDIA's rate limit was reached (429). Resume the same run after the limit resets.",
            }
            raise NvidiaError(messages.get(error.status_code, f"NVIDIA returned HTTP {error.status_code}.")) from None
        except (APIConnectionError, TransportError):
            raise NvidiaError("The NVIDIA request timed out or could not connect. Resume the same run to continue.") from None
        except APIError:
            raise NvidiaError("The NVIDIA response could not be read. Resume the same run to continue.") from None

        if not finish_reason:
            raise NvidiaError("NVIDIA did not report a completion status. Resume the same run to continue.")
        return {
            "index": 0,
            "message": {"role": "assistant", "content": content},
            "finish_reason": finish_reason,
            "provider": {**record, "stream": self.streaming},
        }
