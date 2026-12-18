"""Build LangChain chat and embedding models for the travel planner."""

import os
from functools import lru_cache

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel

# The first chat model in each provider's catalogue is its default.
MODELS = {
    "groq": (
        "openai/gpt-oss-120b",
        "allam-2-7b",
        "llama-3.3-70b-versatile",
        "openai/gpt-oss-20b",
        "openai/gpt-oss-safeguard-20b",
        "qwen/qwen3.8-27b",
    ),
    "gemini": (
        "gemini-3.8-flash",
        "gemini-3.8-pro",
        "gemini-3.6-flash",
    ),
    "openrouter": (
        "openrouter/free",
        "google/gemini-2.5-flash",
        "google/gemma-4-26b-a4b-it:free",
        "google/gemma-4-31b-it:free",
        "liquid/lfm-3-1.7b:free",
        "meta/muse-ember-1.1:free",
        "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "nvidia/nemotron-3.5-lightning:free",
        "nvidia/nemotron-3.5-super-vl:free",
        "particle-ai/particle-1:free",
        "recursive/flint-v1.1:free",
        "scaledown/toolcall:free",
        "~recursive/flint-latest:free",
    ),
    "ollama": ("qwen3:1.7b",),
}


EMBEDDING_MODELS = {
    "ollama": ("nomic-embed-text:latest",),
}


def get_embeddings(model: str | None = None) -> Embeddings:
    """Build an Ollama embedding client independently of the chat configuration."""
    from langchain_ollama import OllamaEmbeddings

    if model is None:
        model = os.getenv("OLLAMA_EMBED_MODEL", EMBEDDING_MODELS["ollama"][0])
    model = model.strip()
    if not model:
        raise ValueError("Set a nonempty Ollama embedding model ID.")
    return OllamaEmbeddings(
        model=model, base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    )


@lru_cache(maxsize=8)
def get_llm(provider: str | None = None, model: str | None = None) -> BaseChatModel:
    """Use explicit arguments, then environment settings, then provider defaults."""
    provider = (
        (provider if provider is not None else os.getenv("LLM_PROVIDER", "ollama"))
        .strip()
        .lower()
    )
    if provider not in MODELS:
        raise ValueError(
            f"Unknown provider {provider!r}. Choose from {', '.join(MODELS)}."
        )

    if model is None:
        model = (
            os.getenv("LLM_MODEL")
            or os.getenv(f"{provider.upper()}_MODEL")
            or MODELS[provider][0]
        )
    model = model.strip()
    if not model:
        raise ValueError("Set a nonempty chat model ID.")

    if provider == "ollama":
        from langchain_ollama import ChatOllama

        if model.split(":")[0] == "nomic-embed-text" or model == os.getenv(
            "OLLAMA_EMBED_MODEL"
        ):
            raise ValueError(
                f"{model!r} is an embedding model. Set an Ollama chat model."
            )
        return ChatOllama(
            model=model, base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        )

    if provider == "groq":
        from langchain_groq import ChatGroq

        return ChatGroq(model=model)

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=model)

    from langchain_openai import ChatOpenAI

    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise ValueError("Set OPENROUTER_API_KEY to use OpenRouter.")
    return ChatOpenAI(model=model, base_url="https://openrouter.ai/api/v1", api_key=key)
