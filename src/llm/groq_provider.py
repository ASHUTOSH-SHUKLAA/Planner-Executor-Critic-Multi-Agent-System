"""
Groq LLM Provider (Fallback & Standalone Engine).
Uses Groq's OpenAI-compatible Chat Completions REST API via httpx (no extra SDK required).
Supports automatic model failover across Groq Llama models, JSON schema enforcement,
and token/cost telemetry.
"""

import json
import logging
import os
import time
from typing import Any, Dict, List, Optional, Tuple, Type, TypeVar

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

from src.llm.base import BaseLLMProvider, LLMResponse

load_dotenv()
logger = logging.getLogger("triadflow.llm.groq")

T = TypeVar("T", bound=BaseModel)

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODELS_URL = "https://api.groq.com/openai/v1/models"

SUPPORTED_GROQ_MODELS: List[str] = [
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-120b",
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "qwen/qwen3-32b",
    "openai/gpt-oss-20b",
    "llama-3.1-8b-instant",
]

GROQ_PRICING: Dict[str, Dict[str, float]] = {
    "llama-3.3-70b-versatile": {
        "prompt": 0.59 / 1_000_000,
        "completion": 0.79 / 1_000_000,
    },
    "llama-3.1-8b-instant": {
        "prompt": 0.05 / 1_000_000,
        "completion": 0.08 / 1_000_000,
    },
    "openai/gpt-oss-120b": {
        "prompt": 0.15 / 1_000_000,
        "completion": 0.60 / 1_000_000,
    },
    "openai/gpt-oss-20b": {
        "prompt": 0.075 / 1_000_000,
        "completion": 0.30 / 1_000_000,
    },
}

DEFAULT_GROQ_PRICING = {"prompt": 0.59 / 1_000_000, "completion": 0.79 / 1_000_000}


def _strip_markdown_fences(raw_text: str) -> str:
    clean_text = raw_text.strip()
    if clean_text.startswith("```json"):
        clean_text = clean_text[7:]
    elif clean_text.startswith("```"):
        clean_text = clean_text[3:]
    if clean_text.endswith("```"):
        clean_text = clean_text[:-3]
    return clean_text.strip()


def _repair_truncated_json(clean_text: str) -> str:
    repaired = clean_text
    if not repaired.endswith("}"):
        num_quotes = repaired.count('"') - repaired.count(r'\"')
        if num_quotes % 2 != 0:
            repaired += '"'
        open_brackets = repaired.count("[") - repaired.count("]")
        if open_brackets > 0:
            repaired += "]" * open_brackets
        open_braces = repaired.count("{") - repaired.count("}")
        if open_braces > 0:
            repaired += "}" * open_braces
    return repaired


class GroqProvider(BaseLLMProvider):
    """
    Groq Cloud Provider for fast text generation and JSON structured outputs
    using OpenAI-compatible Chat Completions over HTTPS.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        default_model: Optional[str] = None,
        timeout_seconds: float = 45.0,
    ):
        self.api_key = (api_key or os.getenv("GROQ_API_KEY", "")).strip()
        if not self.api_key:
            raise ValueError(
                "GROQ_API_KEY is not set. Please add GROQ_API_KEY=your_key to your environment."
            )
        self.default_model = (
            default_model or os.getenv("GROQ_MODEL", "").strip() or SUPPORTED_GROQ_MODELS[0]
        )
        self.timeout_seconds = timeout_seconds
        self._discovered_models: Optional[List[str]] = None

    def _calculate_cost(self, model: str, prompt_tokens: int, completion_tokens: int) -> float:
        rates = GROQ_PRICING.get(model, DEFAULT_GROQ_PRICING)
        cost = (prompt_tokens * rates["prompt"]) + (completion_tokens * rates["completion"])
        return round(cost, 6)

    def _fetch_accessible_models(self) -> List[str]:
        """Queries Groq /openai/v1/models for chat models enabled on this API key."""
        if self._discovered_models is not None:
            return self._discovered_models
        try:
            headers = {"Authorization": f"Bearer {self.api_key}"}
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(GROQ_MODELS_URL, headers=headers)
                if resp.status_code == 200:
                    items = resp.json().get("data") or []
                    excluded = ("whisper", "guard", "tts", "orpheus", "playai")
                    ids = [
                        m["id"]
                        for m in items
                        if isinstance(m, dict)
                        and m.get("id")
                        and m.get("active", True)
                        and not any(tok in m["id"].lower() for tok in excluded)
                    ]
                    if ids:
                        self._discovered_models = ids
                        return ids
        except Exception as err:
            logger.debug(f"[GroqProvider] Could not list Groq models: {err}")
        self._discovered_models = []
        return []

    def _candidate_models(self, requested_model: Optional[str]) -> List[str]:
        primary = (requested_model or self.default_model).strip()
        if primary.startswith("gemini"):
            primary = self.default_model
        candidates: List[str] = [primary]
        for fallback in SUPPORTED_GROQ_MODELS:
            if fallback not in candidates:
                candidates.append(fallback)
        accessible = self._fetch_accessible_models()
        if accessible:
            accessible_set = set(accessible)
            filtered = [m for m in candidates if m in accessible_set]
            for m in accessible:
                if m not in filtered:
                    filtered.append(m)
            if filtered:
                return filtered
        return candidates

    def _post_chat_completion(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int,
        json_mode: bool = False,
    ) -> Tuple[Dict[str, Any], str]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(GROQ_API_URL, headers=headers, json=payload)
            if resp.status_code != 200:
                raise RuntimeError(f"Groq API error ({resp.status_code}): {resp.text}")
            return resp.json(), model

    def _call_with_failover(
        self,
        requested_model: Optional[str],
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int,
        json_mode: bool = False,
    ) -> Tuple[Dict[str, Any], str]:
        candidates = self._candidate_models(requested_model)
        last_error: Optional[Exception] = None
        for idx, candidate in enumerate(candidates):
            try:
                return self._post_chat_completion(
                    model=candidate,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                )
            except Exception as err:
                last_error = err
                if idx + 1 < len(candidates):
                    logger.warning(
                        f"[GroqProvider] Model '{candidate}' failed ({err}); switching to '{candidates[idx + 1]}'"
                    )
                    continue
                raise
        raise RuntimeError(f"All Groq candidate models failed: {last_error}")

    def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
    ) -> LLMResponse[None]:
        start_time = time.perf_counter()
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        data, actual_model = self._call_with_failover(
            requested_model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=False,
        )

        choices = data.get("choices") or []
        raw_text = choices[0].get("message", {}).get("content", "") if choices else ""
        usage = data.get("usage") or {}
        prompt_tokens = int(usage.get("prompt_tokens") or 0)
        completion_tokens = int(usage.get("completion_tokens") or 0)
        total_tokens = int(usage.get("total_tokens") or (prompt_tokens + completion_tokens))
        latency = time.perf_counter() - start_time

        return LLMResponse[None](
            raw_content=raw_text,
            parsed=None,
            model=actual_model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            latency_seconds=round(latency, 3),
            estimated_cost_usd=self._calculate_cost(actual_model, prompt_tokens, completion_tokens),
        )

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: Type[T],
        model: Optional[str] = None,
        temperature: float = 0.1,
        max_tokens: int = 4096,
        max_validation_retries: int = 2,
    ) -> LLMResponse[T]:
        start_time = time.perf_counter()
        schema_json = json.dumps(response_model.model_json_schema(), indent=2)
        structured_system_prompt = (
            f"{system_prompt}\n\n"
            f"You MUST respond with a single valid JSON object strictly conforming to this JSON Schema:\n"
            f"```json\n{schema_json}\n```\n"
            f"Do not include markdown fences or any text outside the JSON object."
        )

        candidates = self._candidate_models(model)
        last_error: Optional[Exception] = None
        errors_by_model: List[str] = []
        total_prompt_tokens = 0
        total_completion_tokens = 0

        for candidate in candidates:
            current_user_prompt = user_prompt
            for attempt in range(max_validation_retries + 1):
                messages = [
                    {"role": "system", "content": structured_system_prompt},
                    {"role": "user", "content": current_user_prompt},
                ]
                try:
                    data, actual_model = self._post_chat_completion(
                        model=candidate,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        json_mode=True,
                    )
                except Exception as err:
                    last_error = err
                    errors_by_model.append(f"{candidate}: {err}")
                    logger.warning(f"[GroqProvider] Candidate '{candidate}' request failed: {err}")
                    break

                usage = data.get("usage") or {}
                total_prompt_tokens += int(usage.get("prompt_tokens") or 0)
                total_completion_tokens += int(usage.get("completion_tokens") or 0)

                choices = data.get("choices") or []
                raw_text = choices[0].get("message", {}).get("content", "") if choices else "{}"
                clean_text = _strip_markdown_fences(raw_text)

                parsed_obj: Optional[T] = None
                try:
                    parsed_obj = response_model.model_validate_json(clean_text)
                except (ValidationError, json.JSONDecodeError) as val_err:
                    try:
                        parsed_obj = response_model.model_validate_json(_repair_truncated_json(clean_text))
                    except Exception:
                        last_error = val_err
                        if attempt < max_validation_retries:
                            current_user_prompt = (
                                f"{user_prompt}\n\n"
                                f"Your previous response failed JSON schema validation:\n{val_err}\n\n"
                                f"Previous output:\n{raw_text}\n\n"
                                "Return ONLY a valid JSON object strictly matching the schema."
                            )
                            continue
                        errors_by_model.append(f"{candidate}: {val_err}")
                        break

                if parsed_obj is not None:
                    latency = time.perf_counter() - start_time
                    return LLMResponse[T](
                        raw_content=raw_text,
                        parsed=parsed_obj,
                        model=actual_model,
                        prompt_tokens=total_prompt_tokens,
                        completion_tokens=total_completion_tokens,
                        total_tokens=total_prompt_tokens + total_completion_tokens,
                        latency_seconds=round(latency, 3),
                        estimated_cost_usd=self._calculate_cost(
                            actual_model, total_prompt_tokens, total_completion_tokens
                        ),
                    )

        summary = " | ".join(errors_by_model) if errors_by_model else str(last_error)
        raise ValueError(
            f"Groq failed to produce valid {response_model.__name__} after exhausting candidate models: {summary}"
        )
