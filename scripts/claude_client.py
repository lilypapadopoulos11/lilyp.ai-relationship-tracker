"""Shared Anthropic API utility for lilyp.ai Content Studio agents."""

import os
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
import anthropic

load_dotenv(Path(__file__).parent.parent / "config" / "secrets.env")

_ROOT = Path(__file__).parent.parent
_client: Optional[anthropic.Anthropic] = None
_lily_context_cache: Optional[str] = None

DEFAULT_MODEL = "claude-opus-4-6"
FAST_MODEL = "claude-haiku-4-5-20251001"


def _get_client() -> anthropic.Anthropic:
    """Lazy-init the Anthropic client."""
    global _client
    if _client is None:
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY not set in config/secrets.env")
        _client = anthropic.Anthropic(api_key=api_key)
    return _client


def call_claude(
    system_prompt: str,
    user_message: str,
    model: str = DEFAULT_MODEL,
    max_tokens: int = 2048,
) -> str:
    """
    Make a single Claude API call and return the text response.

    Args:
        system_prompt: The system-level instructions for the model.
        user_message: The user turn content.
        model: Claude model ID to use.
        max_tokens: Maximum tokens in the response.

    Returns:
        The model's text response as a string.
    """
    client = _get_client()
    message = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
    )
    return message.content[0].text


def load_lily_context(force_reload: bool = False) -> str:
    """
    Load and combine all Lily source-of-truth context files from config/lily_context/.

    Reads all .md files in config/lily_context/, concatenates them, and caches
    the result. Returns an empty string if the directory doesn't exist yet.

    Args:
        force_reload: If True, bypass the cache and reload from disk.

    Returns:
        Combined context string, or empty string if no context files found.
    """
    global _lily_context_cache
    if _lily_context_cache is not None and not force_reload:
        return _lily_context_cache

    context_dir = _ROOT / "config" / "lily_context"
    if not context_dir.exists():
        _lily_context_cache = ""
        return ""

    parts = []
    for md_file in sorted(context_dir.glob("*.md")):
        if md_file.name.startswith("_") or md_file.name == "README.md":
            continue
        content = md_file.read_text(encoding="utf-8").strip()
        if content:
            parts.append(f"## {md_file.stem.replace('_', ' ').title()}\n\n{content}")

    _lily_context_cache = "\n\n---\n\n".join(parts)
    return _lily_context_cache


def load_prompt(prompt_file: str) -> str:
    """
    Load a system prompt from the prompts/ directory.

    Args:
        prompt_file: Filename relative to prompts/, e.g. "analyst_system.md".

    Returns:
        The prompt text as a string.
    """
    path = _ROOT / "prompts" / prompt_file
    if not path.exists():
        raise FileNotFoundError(f"Prompt file not found: {path}")
    return path.read_text(encoding="utf-8")
