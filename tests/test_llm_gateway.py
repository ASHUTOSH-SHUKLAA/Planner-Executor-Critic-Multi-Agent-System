"""
Unit tests for LLM Gateway cost calculation, initialization, and error handling with Google Gemini.
"""

import pytest
from src.llm.client import LLMGateway, MODEL_PRICING


def test_missing_api_key_raises_error(monkeypatch):
    """Verify that omitting the API key raises an instructive error."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(ValueError) as exc:
        LLMGateway(api_key=None, groq_api_key="")
    assert "GEMINI_API_KEY is not set" in str(exc.value)


def test_cost_calculation_gemini_flash_lite():
    """Verify that token pricing math matches published Gemini Flash Lite rates."""
    gateway = LLMGateway(api_key="dummy_gemini_key_for_testing")
    
    # 1,000 prompt tokens @ $0.05/M = $0.00005
    # 2,000 completion tokens @ $0.20/M = $0.00040
    # Total = 0.000450
    cost = gateway._calculate_cost("gemini-flash-lite-latest", 1000, 2000)
    assert cost == 0.000450


def test_cost_calculation_gemini_pro():
    """Verify Gemini Pro pricing math."""
    gateway = LLMGateway(api_key="dummy_gemini_key_for_testing")
    
    # 1,000 prompt tokens @ $1.25/M = $0.00125
    # 1,000 completion tokens @ $5.00/M = $0.00500
    # Total = 0.006250
    cost = gateway._calculate_cost("gemini-2.5-pro", 1000, 1000)
    assert cost == 0.006250


def test_groq_only_initialization(monkeypatch):
    """Verify LLMGateway initializes with Groq when only GROQ_API_KEY is present."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    gateway = LLMGateway(api_key="", groq_api_key="dummy_groq_key")
    assert gateway.provider_name == "groq"
    assert gateway.default_model == "llama-3.3-70b-versatile"


def test_groq_fallback_on_gemini_geoblock(monkeypatch):
    """Verify Gemini 400 FAILED_PRECONDITION triggers seamless Groq failover and sticky switch."""
    from pydantic import BaseModel
    from src.llm.base import LLMResponse

    class SamplePlan(BaseModel):
        title: str

    gateway = LLMGateway(api_key="dummy_gemini_key", groq_api_key="dummy_groq_key")

    def fail_gemini(*args, **kwargs):
        raise ValueError(
            "Failed to produce valid SamplePlan after exhausting candidate models: "
            "400 FAILED_PRECONDITION. {'error': {'code': 400, 'message': 'User location is not supported for the API use.'}}"
        )

    def ok_groq_structured(*args, **kwargs):
        return LLMResponse[SamplePlan](
            raw_content='{"title": "Recovered via Groq"}',
            parsed=SamplePlan(title="Recovered via Groq"),
            model="llama-3.3-70b-versatile",
            prompt_tokens=10,
            completion_tokens=5,
            total_tokens=15,
            latency_seconds=0.1,
            estimated_cost_usd=0.00001,
        )

    def ok_groq_text(*args, **kwargs):
        return LLMResponse[None](
            raw_content="Groq text response",
            parsed=None,
            model="llama-3.3-70b-versatile",
            prompt_tokens=8,
            completion_tokens=4,
            total_tokens=12,
            latency_seconds=0.1,
            estimated_cost_usd=0.00001,
        )

    monkeypatch.setattr(gateway.provider, "generate_structured", fail_gemini)
    monkeypatch.setattr(gateway.fallback_provider, "generate_structured", ok_groq_structured)
    monkeypatch.setattr(gateway.fallback_provider, "generate_text", ok_groq_text)

    res = gateway.generate_structured("sys", "usr", SamplePlan)
    assert res.parsed is not None
    assert res.parsed.title == "Recovered via Groq"
    assert res.model == "llama-3.3-70b-versatile"
    assert gateway.provider_name == "groq"

    text_res = gateway.generate_text("sys", "usr")
    assert text_res.raw_content == "Groq text response"
