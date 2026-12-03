"""
Loads the prompt files in ai/prompts/.

Big picture: each prompt is a Markdown file starting with `<!-- version: N -->`. HTML comments
in the file explain *why* each instruction is there, for the next person to edit it; they
are stripped before the text is sent. The version is part of the cache key, so changing a
prompt (and bumping its version) makes Adrian ask again instead of reusing old answers.
"""

import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

PROMPTS_DIR = Path(__file__).parent / "prompts"
VERSION = re.compile(r"<!--\s*version:\s*(\d+)\s*-->")
COMMENT = re.compile(r"<!--.*?-->\s*", re.DOTALL)


@dataclass(frozen=True)
class Prompt:
    purpose: str  # the file name, e.g. "grade_notice"
    version: int
    text: str  # what is sent as the system prompt (comments removed)


@cache
def load(purpose: str) -> Prompt:
    """The prompt `ai/prompts/<purpose>.md`. A missing version line is a bug: fail loudly."""
    raw = (PROMPTS_DIR / f"{purpose}.md").read_text()
    version = VERSION.search(raw)
    if version is None:
        raise ValueError(f"prompt {purpose} has no <!-- version: N --> line")
    return Prompt(purpose=purpose, version=int(version.group(1)), text=COMMENT.sub("", raw).strip())
