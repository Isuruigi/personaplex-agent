from openai import AsyncOpenAI
from src.config import settings
from src.tools.voice_tools import TOOL_DEFINITIONS, execute_tool
import json
import logging

logger = logging.getLogger(__name__)
client = AsyncOpenAI(api_key=settings.openai_api_key)

class ConversationManager:
    def __init__(self, system_prompt, max_history=40):
        self.system_prompt = system_prompt
        self.history = [{"role": "system", "content": system_prompt}]
        self.max_history = max_history  # 40 = 20 full exchanges — enough for any call

    def add_user_message(self, text):
        self.history.append({"role": "user", "content": text})
        # Keep: system + first 4 messages (initial context) + last N messages
        # This ensures the user's name, country etc. from turn 1 is never forgotten
        if len(self.history) > self.max_history + 1:
            anchor = self.history[:5]   # system + first 2 exchanges (critical context)
            recent = self.history[-( self.max_history - 4):]
            self.history = anchor + recent

    async def get_response(self):
        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=self.history,
            tools=TOOL_DEFINITIONS,
            stream=True,
            max_tokens=settings.max_response_tokens,
        )

        full_content = ""
        tool_calls_buffer = {}

        async for chunk in response:
            delta = chunk.choices[0].delta
            if delta.content:
                full_content += delta.content
                yield {"type": "text", "content": delta.content}
            if delta.tool_calls:
                # Basic tool call buffering (simplified)
                for tc in delta.tool_calls:
                    idx = tc.index
                    if idx not in tool_calls_buffer:
                        tool_calls_buffer[idx] = {"id": tc.id, "name": tc.function.name or "", "args": tc.function.arguments or ""}
                    else:
                        if tc.function.name: tool_calls_buffer[idx]["name"] += tc.function.name
                        if tc.function.arguments: tool_calls_buffer[idx]["args"] += tc.function.arguments

        if tool_calls_buffer:
            # Handle tool execution and follow-up
            for idx, tc in tool_calls_buffer.items():
                yield {"type": "tool_use", "tool": tc["name"], "args": tc["args"]}
                result = await execute_tool(tc["name"], json.loads(tc["args"]))
                yield {"type": "tool_result", "tool": tc["name"], "result": result}
                # (Simplified follow-up logic would go here)
        
        if full_content:
            self.history.append({"role": "assistant", "content": full_content})
