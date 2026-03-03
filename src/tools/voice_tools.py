import httpx
import json
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get current weather for a city.",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string"}},
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_time",
            "description": "Get the current date and time.",
            "parameters": {"type": "object", "properties": {}},
        },
    }
]

async def execute_tool(name: str, args: dict) -> str:
    if name == "get_weather":
        city = args.get("city", "London")
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"https://wttr.in/{city}?format=3")
            return resp.text.strip() if resp.status_code == 200 else "Weather unavailable."
    elif name == "get_time":
        return datetime.now().strftime("%I:%M %p on %A, %B %d, %Y")
    return "Unknown tool."
