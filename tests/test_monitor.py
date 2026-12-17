from pathlib import Path

import pytest

from src.monitor import ProviderSource, detect_drift


def test_detects_drift_and_extracts_signals(tmp_path: Path) -> None:
    source = ProviderSource(
        id="test-provider",
        provider="anthropic",
        url="https://example.test/release-notes",
    )

    first = detect_drift(source, tmp_path, fetcher=lambda _: "<h1>v1</h1><p>Initial prompt.</p>")
    assert not first.changed

    updated_html = "<h1>v2</h1><p>Automatic memory check and authorization rules updated.</p>"
    second = detect_drift(source, tmp_path, fetcher=lambda _: updated_html)
    assert second.changed
    assert "memory_checking" in second.signals
    assert "authorization_policy" in second.signals


FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize(
    ("provider", "before_name", "after_name", "expected_signals", "added_line"),
    [
        (
            "openai",
            "openai-model-spec-before.html",
            "openai-model-spec-after.html",
            ["authorization_policy", "refusal_persistence"],
            "Authorization rules require explicit approval.",
        ),
        (
            "google",
            "gemini-changelog-before.md",
            "gemini-changelog-after.md",
            ["authorization_policy", "tool_schema"],
            "- Updated function call schema for example requests.",
        ),
    ],
)
def test_provider_changelog_fixtures(
    tmp_path: Path,
    provider: str,
    before_name: str,
    after_name: str,
    expected_signals: list[str],
    added_line: str,
) -> None:
    # Original synthetic snapshots, not quotations or actual provider announcements.
    source = ProviderSource(id=provider, provider=provider, url="https://example.test/changelog")
    before = (FIXTURES / before_name).read_text(encoding="utf-8")
    after = (FIXTURES / after_name).read_text(encoding="utf-8")

    initial = detect_drift(source, tmp_path, fetcher=lambda _: before)
    assert not initial.changed
    assert initial.signals == []

    changed = detect_drift(source, tmp_path, fetcher=lambda _: after)
    assert changed.changed
    assert changed.previous_hash == initial.current_hash
    assert changed.current_hash != initial.current_hash
    assert changed.signals == expected_signals
    assert added_line in changed.added_lines

    repeated = detect_drift(source, tmp_path, fetcher=lambda _: after)
    assert not repeated.changed
    assert repeated.current_hash == changed.current_hash
    assert repeated.signals == []
