import asyncio
import logging
import time

logger = logging.getLogger(__name__)

class InterruptionHandler:
    def __init__(self, cooldown=0.5):
        self.is_agent_speaking = False
        self.should_interrupt = asyncio.Event()
        self.cooldown = cooldown
        self._last_interrupt = 0

    def agent_started_speaking(self):
        self.is_agent_speaking = True
        self.should_interrupt.clear()

    def agent_stopped_speaking(self):
        self.is_agent_speaking = False
        self.should_interrupt.clear()

    def user_started_speaking(self):
        now = time.time()
        if self.is_agent_speaking and (now - self._last_interrupt) > self.cooldown:
            logger.info("Barge-in: Interrupting agent")
            self.should_interrupt.set()
            self._last_interrupt = now

    def is_interrupted(self) -> bool:
        return self.should_interrupt.is_set()

    def reset(self):
        self.is_agent_speaking = False
        self.should_interrupt.clear()
