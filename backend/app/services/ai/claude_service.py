"""Claude API service wrapper with structured output enforcement."""

import json
import logging
from typing import Any, TypeVar

import anthropic
from pydantic import BaseModel, ValidationError

from backend.app.core.config import get_settings
from backend.app.services.ai.prompts import PromptTemplates

logger = logging.getLogger(__name__)
settings = get_settings()

T = TypeVar("T", bound=BaseModel)


class ClaudeService:
    """Wrapper around Claude API with structured output, retry logic, and audit hooks."""

    def __init__(self):
        self.client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.model = settings.CLAUDE_MODEL
        self.max_tokens = settings.CLAUDE_MAX_TOKENS
        self.temperature = settings.CLAUDE_TEMPERATURE
        self.max_retries = settings.AI_MAX_RETRIES

    async def generate_structured(
        self,
        prompt: str,
        system_prompt: str,
        response_model: type[T],
        context: dict[str, Any] | None = None,
    ) -> T:
        """Call Claude and parse response into a Pydantic model.

        Retries on parse failure with error feedback to Claude.
        """
        messages = [{"role": "user", "content": prompt}]
        last_error = None

        for attempt in range(self.max_retries):
            try:
                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=self.max_tokens,
                    temperature=self.temperature,
                    system=system_prompt,
                    messages=messages,
                )

                raw_text = response.content[0].text
                json_str = self._extract_json(raw_text)
                parsed = response_model.model_validate_json(json_str)

                logger.info(
                    "Claude structured response OK",
                    extra={"model": response_model.__name__, "attempt": attempt + 1},
                )
                return parsed

            except (ValidationError, json.JSONDecodeError) as e:
                last_error = e
                logger.warning(
                    f"Claude output parse failed (attempt {attempt + 1}): {e}"
                )
                # Feed error back to Claude for self-correction
                messages.append({"role": "assistant", "content": raw_text})
                messages.append({
                    "role": "user",
                    "content": (
                        f"Your response did not match the required JSON schema. "
                        f"Error: {str(e)}\n\n"
                        f"Please respond ONLY with valid JSON matching this schema:\n"
                        f"{response_model.model_json_schema()}"
                    ),
                })
            except anthropic.APIError as e:
                logger.error(f"Claude API error: {e}")
                raise

        raise ValueError(
            f"Failed to get valid structured output after {self.max_retries} attempts. "
            f"Last error: {last_error}"
        )

    async def generate_raw(
        self,
        prompt: str,
        system_prompt: str,
    ) -> str:
        """Call Claude and return raw text response."""
        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            system=system_prompt,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text

    def _extract_json(self, text: str) -> str:
        """Extract JSON from Claude's response, handling markdown code blocks."""
        text = text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            # Remove first and last lines (```json and ```)
            json_lines = []
            in_block = False
            for line in lines:
                if line.strip().startswith("```") and not in_block:
                    in_block = True
                    continue
                elif line.strip() == "```" and in_block:
                    break
                elif in_block:
                    json_lines.append(line)
            return "\n".join(json_lines)

        # Try to find JSON object or array
        for start_char, end_char in [("{", "}"), ("[", "]")]:
            start = text.find(start_char)
            end = text.rfind(end_char)
            if start != -1 and end != -1 and end > start:
                return text[start : end + 1]

        return text
