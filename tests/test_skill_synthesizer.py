from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[4]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from usr.plugins.skill_synthesizer.extensions.python.monologue_end._50_synthesize_skill import (
    SynthesizeSkill,
    resolve_existing_skill,
    validate_generated_skill_markdown,
)


class FakeTask:
    def is_alive(self) -> bool:
        return True


class FakeLog:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    def log(self, type: str, heading: str | None = None, content: str | None = None, **kwargs):
        entry = {"type": type, "heading": heading or "", "content": content or "", **kwargs}
        self.entries.append(entry)
        return FakeLogItem(entry)


class FakeLogItem:
    def __init__(self, entry: dict) -> None:
        self.entry = entry

    def update(self, **kwargs) -> None:
        self.entry.update(kwargs)

    def stream(self, **kwargs) -> None:
        self.entry.update(kwargs)


class FakeContext:
    def __init__(self) -> None:
        self.data: dict[str, object] = {}
        self.log = FakeLog()
        self.task = FakeTask()


class FakeHistory:
    def __init__(self, text: str) -> None:
        self._text = text

    def output_text(self, human_label: str = "user", ai_label: str = "assistant") -> str:
        return self._text


class FakeAgent:
    def __init__(self, history_text: str, utility_response: str, *, number: int = 0) -> None:
        self.number = number
        self.context = FakeContext()
        self.history = FakeHistory(history_text)
        self._utility_response = utility_response
        self.utility_calls: list[dict[str, object]] = []
        self.prompt_calls: list[tuple[str, dict[str, object]]] = []

    def read_prompt(self, file: str, **kwargs) -> str:
        self.prompt_calls.append((file, kwargs))
        return f"PROMPT::{file}::{kwargs.get('conversation', '')}"

    async def call_utility_model(
        self,
        system: str,
        message: str,
        callback=None,
        background: bool = False,
    ) -> str:
        self.utility_calls.append(
            {
                "system": system,
                "message": message,
                "background": background,
            }
        )
        return self._utility_response


def make_loop_data() -> SimpleNamespace:
    return SimpleNamespace(iteration=0)


@pytest.fixture
def isolated_skill_roots(tmp_path: Path) -> Path:
    skill_root = tmp_path / "usr" / "skills"
    skill_root.mkdir(parents=True)
    return skill_root


def test_validate_generated_skill_rejects_missing_triggers(isolated_skill_roots: Path) -> None:
    skill_md = """---
name: "generated-skill"
description: "A generated skill without trigger phrases."
author: "skill_synthesizer"
metadata:
  source_plugin: "skill_synthesizer"
---

# Generated Skill

## When to Use
Use this when needed.

## The Process
1. Do the thing.
2. Finish the thing.
"""

    issues = validate_generated_skill_markdown(skill_md, isolated_skill_roots)

    assert issues
    assert any("trigger" in issue.lower() for issue in issues)


def test_resolve_existing_skill_refuses_non_plugin_owned_skill(isolated_skill_roots: Path) -> None:
    existing_dir = isolated_skill_roots / "generated-skill"
    existing_dir.mkdir(parents=True)
    (existing_dir / "SKILL.md").write_text(
        """---
name: "generated-skill"
description: "User-authored skill."
author: "Human"
trigger_patterns:
  - "custom work"
---

# Generated Skill

## When to Use
Use carefully.

## The Process
1. Human-authored content lives here.
""",
        encoding="utf-8",
    )

    match = resolve_existing_skill("generated-skill", skill_roots=[isolated_skill_roots])

    assert match is None


def test_resolve_existing_skill_matches_plugin_owned_skill(isolated_skill_roots: Path) -> None:
    existing_dir = isolated_skill_roots / "generated-skill"
    existing_dir.mkdir(parents=True)
    (existing_dir / "SKILL.md").write_text(
        """---
name: "generated-skill"
description: "Generated skill."
author: "skill_synthesizer"
trigger_patterns:
  - "generated work"
metadata:
  source_plugin: "skill_synthesizer"
---

# Generated Skill

## When to Use
Use for generated work.

## The Process
1. Follow the generated process.
""",
        encoding="utf-8",
    )

    match = resolve_existing_skill("generated-skill", skill_roots=[isolated_skill_roots])

    assert match is not None
    assert match.name == "generated-skill"


@pytest.mark.asyncio
async def test_execute_creates_skill_and_next_turn_can_discover_it(
    isolated_skill_roots: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from usr.plugins.skill_synthesizer.extensions.python.monologue_end import _50_synthesize_skill as synth

    monkeypatch.setattr(
        synth,
        "runtime_get_plugin_config",
        lambda *args, **kwargs: {
            "enabled": True,
            "min_solution_confidence": 0.7,
            "max_skills_per_session": 5,
            "cooldown_turns": 3,
            "skip_if_existing_non_plugin_skill": True,
            "min_conversation_chars": 80,
            "synthesis_model": "",
        },
    )
    monkeypatch.setattr(synth, "runtime_get_skills_base_dir", lambda: isolated_skill_roots)
    monkeypatch.setattr(synth, "runtime_get_skill_roots", lambda agent=None: [isolated_skill_roots])
    monkeypatch.setattr(synth, "runtime_validate_skill_md", lambda path: [])

    response = json.dumps(
        {
            "should_write": True,
            "operation": "create",
            "confidence": 0.91,
            "reason": "Reusable recovery steps were derived from the turn.",
            "skill_name": "recover-failed-sync",
            "skill_md": """---
name: "recover-failed-sync"
description: "Recover a failed sync by validating state and replaying the safe steps."
author: "skill_synthesizer"
trigger_patterns:
  - "recover failed sync"
  - "sync recovery"
metadata:
  source_plugin: "skill_synthesizer"
---

# Recover Failed Sync

## When to Use
Use when a sync partially failed and the agent found a reusable recovery sequence.

## The Process
1. Confirm the failed state and capture the specific error.
2. Re-run the safe preparation and recovery commands in order.
3. Verify the expected end state before declaring success.
""",
        }
    )
    history_text = (
        "user: the sync failed after a partial update and left stale state\n"
        "assistant: I inspected the state, found the mismatch, replayed the safe repair steps, "
        "and verified the clean final state for future reuse.\n"
    )
    agent = FakeAgent(history_text, response)

    extension = SynthesizeSkill(agent=agent)
    await extension.execute(loop_data=make_loop_data())

    skill_file = isolated_skill_roots / "recover-failed-sync" / "SKILL.md"
    assert skill_file.exists()
    assert any("created skill" in entry["heading"].lower() for entry in agent.context.log.entries)


@pytest.mark.asyncio
async def test_execute_updates_plugin_owned_skill(
    isolated_skill_roots: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from usr.plugins.skill_synthesizer.extensions.python.monologue_end import _50_synthesize_skill as synth

    existing_dir = isolated_skill_roots / "recover-failed-sync"
    existing_dir.mkdir(parents=True)
    existing_file = existing_dir / "SKILL.md"
    existing_file.write_text(
        """---
name: "recover-failed-sync"
description: "Old generated recovery guidance."
author: "skill_synthesizer"
trigger_patterns:
  - "recover failed sync"
metadata:
  source_plugin: "skill_synthesizer"
---

# Old Skill

## When to Use
Old instructions.

## The Process
1. Old step.
""",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        synth,
        "runtime_get_plugin_config",
        lambda *args, **kwargs: {
            "enabled": True,
            "min_solution_confidence": 0.7,
            "max_skills_per_session": 5,
            "cooldown_turns": 3,
            "skip_if_existing_non_plugin_skill": True,
            "min_conversation_chars": 80,
            "synthesis_model": "",
        },
    )
    monkeypatch.setattr(synth, "runtime_get_skills_base_dir", lambda: isolated_skill_roots)
    monkeypatch.setattr(synth, "runtime_get_skill_roots", lambda agent=None: [isolated_skill_roots])
    monkeypatch.setattr(synth, "runtime_validate_skill_md", lambda path: [])

    response = json.dumps(
        {
            "should_write": True,
            "operation": "update",
            "confidence": 0.95,
            "reason": "The existing synthesized skill should be refreshed.",
            "skill_name": "recover-failed-sync",
            "skill_md": """---
name: "recover-failed-sync"
description: "Updated generated recovery guidance."
author: "skill_synthesizer"
trigger_patterns:
  - "recover failed sync"
  - "repair sync state"
metadata:
  source_plugin: "skill_synthesizer"
---

# Recover Failed Sync

## When to Use
Use for repeated sync repair work.

## The Process
1. Capture the failing state.
2. Replay the known-safe repair sequence.
3. Validate the synchronized final state.
""",
        }
    )
    agent = FakeAgent(
        "assistant: derived an improved reusable sync repair procedure after validating the stale state, "
        "replaying the safe steps, and confirming the repaired final status for future use",
        response,
    )

    extension = SynthesizeSkill(agent=agent)
    await extension.execute(loop_data=make_loop_data())

    contents = existing_file.read_text(encoding="utf-8")
    assert "Updated generated recovery guidance." in contents
    assert any("updated skill" in entry["heading"].lower() for entry in agent.context.log.entries)


@pytest.mark.asyncio
async def test_execute_skips_on_cooldown(
    isolated_skill_roots: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from usr.plugins.skill_synthesizer.extensions.python.monologue_end import _50_synthesize_skill as synth

    monkeypatch.setattr(
        synth,
        "runtime_get_plugin_config",
        lambda *args, **kwargs: {
            "enabled": True,
            "min_solution_confidence": 0.7,
            "max_skills_per_session": 5,
            "cooldown_turns": 3,
            "skip_if_existing_non_plugin_skill": True,
            "min_conversation_chars": 80,
            "synthesis_model": "",
        },
    )
    monkeypatch.setattr(synth, "runtime_get_skills_base_dir", lambda: isolated_skill_roots)
    monkeypatch.setattr(synth, "runtime_get_skill_roots", lambda agent=None: [isolated_skill_roots])
    monkeypatch.setattr(synth, "runtime_validate_skill_md", lambda path: [])
    response = json.dumps(
        {
            "should_write": True,
            "operation": "create",
            "confidence": 0.91,
            "reason": "Would otherwise qualify.",
            "skill_name": "recover-failed-sync",
            "skill_md": "ignored",
        }
    )
    agent = FakeAgent("assistant: found a reusable recovery procedure in a long enough turn", response)
    agent.context.data.update(
        {
            "skill_synthesizer_count": 1,
            "skill_synthesizer_turn": 2,
            "skill_synthesizer_last_turn": 1,
        }
    )

    extension = SynthesizeSkill(agent=agent)
    await extension.execute(loop_data=make_loop_data())

    assert not agent.utility_calls
    assert not list(isolated_skill_roots.rglob("SKILL.md"))


@pytest.mark.asyncio
async def test_execute_skips_low_confidence_response(
    isolated_skill_roots: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from usr.plugins.skill_synthesizer.extensions.python.monologue_end import _50_synthesize_skill as synth

    monkeypatch.setattr(
        synth,
        "runtime_get_plugin_config",
        lambda *args, **kwargs: {
            "enabled": True,
            "min_solution_confidence": 0.8,
            "max_skills_per_session": 5,
            "cooldown_turns": 0,
            "skip_if_existing_non_plugin_skill": True,
            "min_conversation_chars": 80,
            "synthesis_model": "",
        },
    )
    monkeypatch.setattr(synth, "runtime_get_skills_base_dir", lambda: isolated_skill_roots)
    monkeypatch.setattr(synth, "runtime_get_skill_roots", lambda agent=None: [isolated_skill_roots])
    monkeypatch.setattr(synth, "runtime_validate_skill_md", lambda path: [])
    response = json.dumps(
        {
            "should_write": True,
            "operation": "create",
            "confidence": 0.42,
            "reason": "Too weak.",
            "skill_name": "weak-skill",
            "skill_md": """---
name: "weak-skill"
description: "Weak skill."
author: "skill_synthesizer"
trigger_patterns:
  - "weak"
metadata:
  source_plugin: "skill_synthesizer"
---

# Weak Skill

## When to Use
Maybe.

## The Process
1. Something.
""",
        }
    )
    agent = FakeAgent(
        "assistant: long enough conversation text that still should not be persisted because confidence is too low",
        response,
    )

    extension = SynthesizeSkill(agent=agent)
    await extension.execute(loop_data=make_loop_data())

    assert not list(isolated_skill_roots.rglob("SKILL.md"))
