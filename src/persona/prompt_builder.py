from src.persona.role_manager import RoleManager, Persona
from dataclasses import dataclass

@dataclass
class HybridPrompt:
    system_prompt: str
    persona_name: str
    role: str
    voice_sample_path: str
    voice_description: str
    organization: str = ""

class HybridPromptBuilder:
    def __init__(self, personas_dir="personas"):
        self.role_manager = RoleManager(personas_dir)

    def build(self, persona_name, extra_context="") -> HybridPrompt:
        persona = self.role_manager.get_persona(persona_name)
        system_prompt = persona.to_system_prompt()
        if extra_context: system_prompt += f"\n\nContext: {extra_context}"
        
        return HybridPrompt(
            system_prompt=system_prompt,
            persona_name=persona.name,
            role=persona.role,
            voice_sample_path=persona.voice.sample_path,
            voice_description=persona.voice.description,
            organization=persona.organization
        )

    def list_available(self):
        return self.role_manager.list_personas()
