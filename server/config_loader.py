import inspect
import json
import logging
import os
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict

MEM0_CONFIG_FILE_DEFAULT = "/app/config/config.json"

_PROVIDER_SECTION_KEYS = ("llm", "embedder")
_EMBEDDER_CONFIG_KEYS: frozenset[str] | None = None


def _config_file_path(config_path: str | os.PathLike[str] | None = None) -> Path:
    return Path(config_path or os.environ.get("MEM0_CONFIG_FILE", MEM0_CONFIG_FILE_DEFAULT))


EXTERNAL_CONFIG_KEYS = (
    "llm",
    "embedder",
    "custom_instructions",
    "custom_fact_extraction_prompt",
    "version",
)


def parse_env_references(value: Any) -> Any:
    """Resolve ``env:VAR_NAME`` strings to environment variable values."""
    if isinstance(value, dict):
        return {key: parse_env_references(item) for key, item in value.items()}
    if isinstance(value, list):
        return [parse_env_references(item) for item in value]
    if isinstance(value, str) and value.startswith("env:"):
        env_var = value.split(":", 1)[1]
        env_value = os.environ.get(env_var)
        if env_value is not None:
            return env_value
        logging.warning(
            "Environment variable %s is not set; keeping env: reference.", env_var)
    return value


def _merge_config(base: Dict[str, Any], updates: Dict[str, Any]) -> Dict[str, Any]:
    merged = deepcopy(base)
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge_config(merged[key], value)
        else:
            merged[key] = value
    return merged


def _get_embedder_config_keys() -> frozenset[str]:
    global _EMBEDDER_CONFIG_KEYS
    if _EMBEDDER_CONFIG_KEYS is not None:
        return _EMBEDDER_CONFIG_KEYS

    from mem0.configs.embeddings.base import BaseEmbedderConfig

    _EMBEDDER_CONFIG_KEYS = frozenset(
        inspect.signature(
            BaseEmbedderConfig.__init__).parameters.keys() - {"self"}
    )
    return _EMBEDDER_CONFIG_KEYS


def _sanitize_embedder_config(embedder: Dict[str, Any]) -> Dict[str, Any]:
    config = embedder.get("config")
    if not isinstance(config, dict):
        return embedder

    allowed = _get_embedder_config_keys()
    sanitized = {key: value for key, value in config.items() if key in allowed}
    dropped = set(config) - set(sanitized)
    if dropped:
        logging.warning(
            "Ignoring unsupported embedder config keys: %s",
            ", ".join(sorted(dropped)),
        )

    result = deepcopy(embedder)
    result["config"] = sanitized
    return result


def apply_external_config(base: Dict[str, Any], external: Dict[str, Any]) -> Dict[str, Any]:
    """Layer external config over defaults, replacing llm/embedder sections wholesale."""
    merged = deepcopy(base)
    for key, value in external.items():
        if key in _PROVIDER_SECTION_KEYS:
            merged[key] = _sanitize_embedder_config(
                deepcopy(value)) if key == "embedder" else deepcopy(value)
        elif isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge_config(merged[key], value)
        else:
            merged[key] = value
    return merged


def normalize_lmstudio_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure LM Studio LLM config uses a response format the server accepts."""
    normalized = deepcopy(config)
    llm = normalized.get("llm")
    if isinstance(llm, dict) and llm.get("provider") == "lmstudio":
        llm_config = llm.setdefault("config", {})
        response_format = llm_config.get("lmstudio_response_format")
        if not response_format or (
            isinstance(response_format, dict) and response_format.get(
                "type") == "json_object"
        ):
            llm_config["lmstudio_response_format"] = {"type": "text"}
    return normalized


def _extract_config_sections(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Extract Mem0 sections from flat JSON or a ``mem0``-wrapped document."""
    source = raw.get("mem0", raw) if isinstance(raw.get("mem0"), dict) else raw
    return {key: source[key] for key in EXTERNAL_CONFIG_KEYS if key in source}


def load_external_config(config_path: str | os.PathLike[str] | None = None) -> Dict[str, Any]:
    """Load LLM/embedder overrides from an external JSON file, if it exists."""
    path = _config_file_path(config_path)
    if not path.is_file():
        return {}

    try:
        with path.open(encoding="utf-8") as config_file:
            raw = json.load(config_file)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Invalid JSON in Mem0 config file {path}: {exc}") from exc

    if not isinstance(raw, dict):
        raise RuntimeError(
            f"Mem0 config file {path} must contain a JSON object.")

    external = _extract_config_sections(raw)
    if external:
        logging.info("Loaded Mem0 configuration from %s", path)
    return parse_env_references(external)


def build_default_config() -> Dict[str, Any]:
    """Build the initial Mem0 config from environment variables and optional config file."""
    postgres_host = os.environ.get("POSTGRES_HOST", "postgres")
    postgres_port = os.environ.get("POSTGRES_PORT", "5432")
    postgres_db = os.environ.get("POSTGRES_DB", "postgres")
    postgres_user = os.environ.get("POSTGRES_USER", "postgres")
    postgres_password = os.environ.get("POSTGRES_PASSWORD", "postgres")
    postgres_collection_name = os.environ.get(
        "POSTGRES_COLLECTION_NAME", "memories")

    openai_api_key = os.environ.get("OPENAI_API_KEY")
    history_db_path = os.environ.get(
        "HISTORY_DB_PATH", "/app/history/history.db")
    default_llm_model = os.environ.get(
        "MEM0_DEFAULT_LLM_MODEL", "gpt-4.1-nano-2025-04-14")
    default_embedder_model = os.environ.get(
        "MEM0_DEFAULT_EMBEDDER_MODEL", "text-embedding-3-small")

    base_config: Dict[str, Any] = {
        "version": "v1.1",
        "vector_store": {
            "provider": "pgvector",
            "config": {
                "host": postgres_host,
                "port": int(postgres_port),
                "dbname": postgres_db,
                "user": postgres_user,
                "password": postgres_password,
                "collection_name": postgres_collection_name,
                "embedding_model_dims": 768,
            },
        },
        "llm": {
            "provider": "openai",
            "config": {"api_key": openai_api_key, "temperature": 0.2, "model": default_llm_model},
        },
        "embedder": {
            "provider": "openai",
            "config": {"api_key": openai_api_key, "model": default_embedder_model},
        },
        "history_db_path": history_db_path,
    }

    external = load_external_config()
    if not external:
        return base_config

    return normalize_lmstudio_config(apply_external_config(base_config, external))
