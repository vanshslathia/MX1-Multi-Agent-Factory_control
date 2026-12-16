import json
from typing import Any, Dict, List, Optional
import anthropic
from app.config import get_settings


class ClaudeAdapter:
    """
    Modular AI provider adapter for official Anthropic Claude API.
    Zero-Cost Requirement:
    - Reads ANTHROPIC_API_KEY exclusively from environment variables.
    - Never uses unofficial endpoints or cookie workarounds.
    - Never labels local fallback heuristics as live Claude reasoning.
    """

    def __init__(self):
        self.settings = get_settings()

    def status(self) -> Dict[str, Any]:
        has_key = bool(self.settings.anthropic_api_key and self.settings.anthropic_api_key.strip())
        if not has_key:
            return {
                "claude_available": False,
                "model": self.settings.claude_model,
                "blocker": (
                    "ANTHROPIC_API_KEY is not configured in environment variables. "
                    "Zero-cost Claude API credits are unavailable; live Claude mode is blocked "
                    "and local policy engine fallback is clearly labeled separately."
                ),
            }
        return {
            "claude_available": True,
            "model": self.settings.claude_model,
            "blocker": None,
        }

    def is_available(self) -> bool:
        return bool(self.settings.anthropic_api_key and self.settings.anthropic_api_key.strip())

    def call_with_tool(
        self,
        system_prompt: str,
        user_payload: Dict[str, Any],
        tool_definition: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        if not self.is_available():
            raise RuntimeError(
                "Claude integration unavailable: ANTHROPIC_API_KEY is not set in environment."
            )

        client = anthropic.Anthropic(api_key=self.settings.anthropic_api_key)
        response = client.messages.create(
            model=self.settings.claude_model,
            max_tokens=1200,
            temperature=0.1,
            system=system_prompt,
            tools=[tool_definition],
            tool_choice={"type": "tool", "name": tool_definition["name"]},
            messages=[
                {
                    "role": "user",
                    "content": json.dumps(user_payload, default=str),
                }
            ],
        )
        for block in response.content:
            if getattr(block, "type", None) == "tool_use" and block.name == tool_definition["name"]:
                return dict(block.input)
        return None
