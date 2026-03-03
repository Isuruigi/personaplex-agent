import yaml
import logging
from pathlib import Path
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

@dataclass
class VoiceConfig:
    sample_path: str = ""
    description: str = ""
    speaking_rate: str = "moderate"
    tone: str = "professional"

@dataclass
class Persona:
    name: str = "Assistant"
    organization: str = ""
    role: str = "General Assistant"
    context: str = ""
    knowledge: dict = field(default_factory=dict)
    constraints: list = field(default_factory=list)
    voice: VoiceConfig = field(default_factory=VoiceConfig)

    def to_system_prompt(self) -> str:
        sections = []
        sections.append(f"You are {self.name}, a {self.role}" + (f" at {self.organization}." if self.organization else "."))
        if self.context: sections.append(self.context.strip())
        if self.knowledge: sections.append(f"Key info:\n{self._format_knowledge(self.knowledge)}")
        if self.constraints:
            cons = "\n".join(f"- {c}" for c in self.constraints)
            sections.append(f"Rules:\n{cons}")
        sections.append(
            "Voice Interaction Guidelines:\n"
            "- Concise 1-3 sentence responses.\n"
            "- No markdown or formatting.\n"
            "- Use natural filler words occasionally.\n"
            "- Speak in a friendly, conversational tone."
        )
        return "\n\n".join(sections)

    def _format_knowledge(self, d, indent=0):
        lines = []
        for k, v in d.items():
            if isinstance(v, dict):
                lines.append(f"{'  '*indent}{k}:\n{self._format_knowledge(v, indent+1)}")
            elif isinstance(v, list):
                lines.append(f"{'  '*indent}{k}: {', '.join(map(str, v))}")
            else:
                lines.append(f"{'  '*indent}{k}: {v}")
        return "\n".join(lines)

class RoleManager:
    def __init__(self, personas_dir="personas"):
        self.p_dir = Path(personas_dir)
        self.personas = {}
        self._load_all()

    def _load_all(self):
        if not self.p_dir.exists(): return
        for f in self.p_dir.glob("*.yaml"):
            with open(f) as stream:
                data = yaml.safe_load(stream).get("persona", {})
                v_data = data.pop("voice", {})
                v_style = v_data.pop("style", {})
                persona = Persona(
                    **data,
                    voice=VoiceConfig(**v_data, **v_style)
                )
                self.personas[f.stem] = persona

    def get_persona(self, name):
        return self.personas.get(name, Persona())

    def list_personas(self):
        return list(self.personas.keys())
