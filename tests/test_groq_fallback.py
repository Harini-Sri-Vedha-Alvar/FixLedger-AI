from types import SimpleNamespace

from app.config import Settings
from app.groq_service import GroqSummaryService


class FakeGroqCompletions:
    def __init__(self):
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="Handover: prior work was temporary."))]
        )


def test_missing_groq_credentials_produce_labelled_extractive_summary():
    service = GroqSummaryService(Settings())

    result = service.summarize(
        "PUMP-001",
        "Any prior work?",
        [{"text": "Temporary mounting adjustment was recorded."}],
        [],
    )

    assert result["source"] == "fallback"
    assert "Temporary mounting adjustment was recorded." in result["text"]
    assert "Groq unavailable" in result["text"]
    assert "diagnos" not in result["text"].lower()


def test_groq_client_receives_only_supplied_asset_context():
    completions = FakeGroqCompletions()
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    service = GroqSummaryService(Settings(), client=client)

    result = service.summarize(
        "PUMP-001",
        "What should I know?",
        [{"text": "Temporary mounting adjustment was recorded."}],
        [{"kind": "incident", "text": "Unusual vibration reported."}],
    )

    assert result["source"] == "groq"
    assert result["text"] == "Handover: prior work was temporary."
    assert completions.calls[0]["model"] == "test-model"
    prompt = str(completions.calls[0]["messages"])
    assert "What should I know?" in prompt
    assert "Temporary mounting adjustment was recorded." in prompt
    assert "Unusual vibration reported." in prompt
