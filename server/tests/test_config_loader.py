import json
import os

import pytest

from config_loader import (
    apply_external_config,
    build_default_config,
    load_external_config,
    normalize_lmstudio_config,
    parse_env_references,
)


def test_parse_env_references_resolves_env_var(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert parse_env_references({"api_key": "env:OPENAI_API_KEY"}) == {"api_key": "sk-test"}


def test_parse_env_references_keeps_missing_env_var():
    assert parse_env_references({"api_key": "env:MISSING_VAR"}) == {"api_key": "env:MISSING_VAR"}


def test_load_external_config_flat_shape(tmp_path, monkeypatch):
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "llm": {
                    "provider": "anthropic",
                    "config": {"model": "claude-sonnet-4-20250514", "api_key": "env:ANTHROPIC_API_KEY"},
                }
            }
        )
    )
    monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-key")

    loaded = load_external_config(config_path)

    assert loaded["llm"]["provider"] == "anthropic"
    assert loaded["llm"]["config"]["api_key"] == "anthropic-key"


def test_load_external_config_mem0_wrapped_shape(tmp_path):
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "mem0": {
                    "embedder": {
                        "provider": "gemini",
                        "config": {"model": "models/text-embedding-004"},
                    }
                }
            }
        )
    )

    loaded = load_external_config(config_path)

    assert loaded["embedder"]["provider"] == "gemini"
    assert loaded["embedder"]["config"]["model"] == "models/text-embedding-004"


def test_load_external_config_missing_file(tmp_path):
    assert load_external_config(tmp_path / "missing.json") == {}


def test_load_external_config_invalid_json(tmp_path):
    config_path = tmp_path / "config.json"
    config_path.write_text("{not json")

    with pytest.raises(RuntimeError, match="Invalid JSON"):
        load_external_config(config_path)


def test_build_default_config_replaces_llm_section(tmp_path, monkeypatch):
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "llm": {
                    "provider": "lmstudio",
                    "config": {
                        "model": "qwen/qwen3.6-35b-a3b:2",
                        "lmstudio_base_url": "http://host.docker.internal:1234/v1",
                    },
                }
            }
        )
    )
    monkeypatch.setenv("MEM0_CONFIG_FILE", str(config_path))
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")

    config = build_default_config()

    assert config["llm"]["provider"] == "lmstudio"
    assert config["llm"]["config"]["model"] == "qwen/qwen3.6-35b-a3b:2"
    assert "api_key" not in config["llm"]["config"]
    assert config["embedder"]["provider"] == "openai"


def test_build_default_config_strips_unsupported_embedder_keys(tmp_path, monkeypatch):
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "embedder": {
                    "provider": "lmstudio",
                    "config": {
                        "model": "text-embedding-nomic-embed-text-v1.5",
                        "lmstudio_base_url": "http://host.docker.internal:1234/v1",
                        "lmstudio_response_format": {"type": "json_schema"},
                    },
                }
            }
        )
    )
    monkeypatch.setenv("MEM0_CONFIG_FILE", str(config_path))

    config = build_default_config()

    assert config["embedder"]["provider"] == "lmstudio"
    assert "lmstudio_response_format" not in config["embedder"]["config"]
    assert config["embedder"]["config"]["lmstudio_base_url"] == "http://host.docker.internal:1234/v1"
