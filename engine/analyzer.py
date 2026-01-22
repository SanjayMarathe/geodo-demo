"""Workflow analyzer - uses Claude to analyze recordings and generate workflows."""

import os
import json
import base64
import uuid
from pathlib import Path
from typing import Optional
from datetime import datetime

import anthropic

from .prompts import SYSTEM_PROMPT, create_analysis_prompt


class WorkflowAnalyzer:
    """Analyzes recorded sessions and generates workflow definitions."""

    def __init__(self, api_key: Optional[str] = None):
        """Initialize the analyzer.

        Args:
            api_key: Anthropic API key. If not provided, uses ANTHROPIC_API_KEY env var.
        """
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("Anthropic API key required. Set ANTHROPIC_API_KEY env var.")

        self.client = anthropic.Anthropic(api_key=self.api_key)
        self.model = "claude-sonnet-4-20250514"

    def analyze_session(
        self,
        session_path: str,
        max_screenshots: int = 10
    ) -> dict:
        """Analyze a recorded session and generate a workflow definition.

        Args:
            session_path: Path to the session directory
            max_screenshots: Maximum number of screenshots to include (for context limits)

        Returns:
            Workflow definition dict
        """
        session_dir = Path(session_path)
        session_file = session_dir / "session.json"

        if not session_file.exists():
            raise FileNotFoundError(f"Session file not found: {session_file}")

        # Load session data
        with open(session_file, "r") as f:
            session_data = json.load(f)

        # Sample screenshots to stay within context limits
        screenshots_dir = session_dir / "screenshots"
        screenshot_paths = self._sample_screenshots(screenshots_dir, max_screenshots)

        # Build messages with images
        messages = self._build_messages(session_data, screenshot_paths)

        # Call Claude
        response = self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            messages=messages
        )

        # Parse the response
        workflow = self._parse_response(response)

        # Add metadata
        workflow["workflow_id"] = str(uuid.uuid4())
        workflow["created_at"] = datetime.utcnow().isoformat() + "Z"
        workflow["source_session"] = session_data.get("session_id")

        return workflow

    def _sample_screenshots(self, screenshots_dir: Path, max_count: int) -> list[Path]:
        """Sample screenshots evenly across the recording."""
        if not screenshots_dir.exists():
            return []

        all_screenshots = sorted(screenshots_dir.glob("*.png"))

        if len(all_screenshots) <= max_count:
            return all_screenshots

        # Sample evenly
        step = len(all_screenshots) / max_count
        indices = [int(i * step) for i in range(max_count)]
        return [all_screenshots[i] for i in indices]

    def _build_messages(self, session_data: dict, screenshot_paths: list[Path]) -> list[dict]:
        """Build the messages array with text and images."""
        content = []

        # Add text prompt
        analysis_prompt = create_analysis_prompt(session_data)
        content.append({
            "type": "text",
            "text": analysis_prompt
        })

        # Add screenshots
        for i, screenshot_path in enumerate(screenshot_paths):
            # Read and encode image
            with open(screenshot_path, "rb") as f:
                image_data = base64.standard_b64encode(f.read()).decode("utf-8")

            content.append({
                "type": "text",
                "text": f"\n--- Screenshot {i + 1}/{len(screenshot_paths)} ---"
            })
            content.append({
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/png",
                    "data": image_data
                }
            })

        return [{"role": "user", "content": content}]

    def _parse_response(self, response) -> dict:
        """Parse Claude's response to extract the workflow JSON."""
        text = response.content[0].text

        # Try to find JSON in the response
        # First, try to find a code block
        import re
        json_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)

        if json_match:
            json_str = json_match.group(1).strip()
        else:
            # Try to find raw JSON
            json_match = re.search(r"\{[\s\S]*\}", text)
            if json_match:
                json_str = json_match.group(0)
            else:
                raise ValueError("Could not find JSON in response")

        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in response: {e}")

    def save_workflow(self, workflow: dict, output_path: str) -> None:
        """Save a workflow definition to a file.

        Args:
            workflow: The workflow definition
            output_path: Path to save the workflow JSON
        """
        with open(output_path, "w") as f:
            json.dump(workflow, f, indent=2)


def analyze_session(session_path: str, api_key: Optional[str] = None) -> dict:
    """Convenience function to analyze a session.

    Args:
        session_path: Path to the session directory
        api_key: Optional Anthropic API key

    Returns:
        Workflow definition dict
    """
    analyzer = WorkflowAnalyzer(api_key)
    return analyzer.analyze_session(session_path)


# CLI interface
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m engine.analyzer <session_path> [output_path]")
        sys.exit(1)

    session_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None

    try:
        analyzer = WorkflowAnalyzer()
        workflow = analyzer.analyze_session(session_path)

        if output_path:
            analyzer.save_workflow(workflow, output_path)
            print(f"Workflow saved to: {output_path}")
        else:
            print(json.dumps(workflow, indent=2))

    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
