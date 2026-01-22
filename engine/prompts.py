"""LLM prompt templates for workflow analysis."""

SYSTEM_PROMPT = """You are an expert at analyzing user desktop interactions and converting them into structured workflow definitions.

You will be given:
1. A sequence of screenshots showing a user performing a task
2. A log of input events (clicks, keypresses) with timestamps

Your job is to:
1. Understand what task the user is performing
2. Break it down into discrete, replayable steps
3. Identify any patterns or loops
4. Generate a structured workflow definition

Focus on SEMANTIC descriptions of targets (e.g., "the Save button" not "pixel 450,320").
This allows the workflow to be replayed even if UI positions change."""


ANALYSIS_PROMPT = """Analyze the following recording session and create a workflow definition.

## Session Information
- Session ID: {session_id}
- Duration: {duration_ms}ms
- Total events: {event_count}

## Input Events
{events_summary}

## Instructions
Based on the screenshots and events, create a workflow definition with:

1. **name**: A short, descriptive name for this workflow
2. **description**: What this workflow accomplishes
3. **steps**: An ordered list of actions to replay, where each step has:
   - action: The type of action (click, type, scroll, wait, switch_app)
   - target: A SEMANTIC description of what to interact with (not coordinates!)
   - value: Any value to input (for type actions)
   - app_context: Which app this action should be performed in

4. **patterns**: Any detected repetition patterns:
   - If actions repeat with slight variations, identify the loop
   - Specify what variable changes between iterations

5. **stop_conditions**: When should this workflow stop:
   - count: Number of iterations
   - text_match: Stop when specific text appears
   - element_gone: Stop when an element disappears

Respond with a valid JSON object matching this schema:
```json
{{
  "name": "string",
  "description": "string",
  "steps": [
    {{
      "action": "click|type|scroll|wait|switch_app",
      "target": "semantic description",
      "value": "optional value for type actions",
      "app_context": "app name"
    }}
  ],
  "patterns": {{
    "type": "none|for_each|while",
    "variable": "what changes",
    "source": "where the variable comes from"
  }},
  "stop_conditions": [
    {{"type": "count|text_match|element_gone", "value": "..."}}
  ]
}}
```"""


STEP_DESCRIPTION_PROMPT = """Describe what the user did in this screenshot sequence.

Look at the screenshots and the corresponding input event:
- Event type: {event_type}
- Event data: {event_data}
- App: {app_name}
- Window: {window_title}

Provide a semantic description of:
1. What UI element was interacted with
2. What the user was trying to accomplish
3. Any context that would help replay this action

Be specific but use semantic identifiers, not coordinates."""


def format_events_summary(events: list) -> str:
    """Format events list for the prompt."""
    lines = []
    for i, event in enumerate(events):
        event_type = event.get("type", "unknown")
        timestamp = event.get("timestamp", 0)

        if event_type == "screenshot":
            lines.append(f"[{timestamp}ms] Screenshot captured")
        elif event_type == "click":
            x, y = event.get("x", 0), event.get("y", 0)
            button = event.get("button", "left")
            app = event.get("app_name", "Unknown")
            window = event.get("window_title", "")
            lines.append(f"[{timestamp}ms] Click ({button}) at ({x}, {y}) in {app} - {window}")
        elif event_type == "keypress":
            key = event.get("key", "")
            app = event.get("app_name", "Unknown")
            lines.append(f"[{timestamp}ms] Keypress '{key}' in {app}")
        elif event_type == "scroll":
            dx, dy = event.get("dx", 0), event.get("dy", 0)
            lines.append(f"[{timestamp}ms] Scroll ({dx}, {dy})")

    return "\n".join(lines)


def create_analysis_prompt(session_data: dict) -> str:
    """Create the full analysis prompt with session data."""
    events_summary = format_events_summary(session_data.get("events", []))

    return ANALYSIS_PROMPT.format(
        session_id=session_data.get("session_id", "unknown"),
        duration_ms=session_data.get("duration_ms", 0),
        event_count=len(session_data.get("events", [])),
        events_summary=events_summary
    )
