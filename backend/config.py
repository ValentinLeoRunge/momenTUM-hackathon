"""Read service configuration locally. Only nonsecret fields enter health responses."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=False)

class Settings:
    pangeai_url = os.getenv("PANGEAI_MCP_URL", "https://mcp.pangeai.com/mcp")
    pangeai_mode = os.getenv("PANGEAI_MODE", "relay")
    analyst_chat_id = os.getenv("PANGEAI_ANALYST_CHAT_ID") or None
    analyst = os.getenv("ANALYST", "on").lower() == "on"
    analyst_wait_s = float(os.getenv("ANALYST_WAIT_S", "120"))
    llm_provider = os.getenv("LLM_PROVIDER", "anthropic")
    llm_model = os.getenv("LLM_MODEL", "")
    planner_mode = os.getenv("PLANNER_MODE", "live")

    def planner_problem(self):
        """A plain reason why live planning cannot start, or None."""
        if self.planner_mode != "live":
            return None
        key = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}.get(self.llm_provider)
        if not key:
            return f"LLM_PROVIDER={self.llm_provider} is not supported; use openai or anthropic in .env"
        if self.llm_provider == "anthropic":
            # Claude also accepts an `ant auth login` profile; the model defaults to claude-opus-5-5.
            profile = Path.home() / ".config/anthropic"
            if not os.getenv(key) and not profile.exists():
                return "Claude needs credentials: run `ant auth login`, or set ANTHROPIC_API_KEY in .env, then restart the backend"
            return None
        if not os.getenv(key):
            return f"{key} is missing. Copy .env.example to .env, add the key and restart the backend"
        if not self.llm_model:
            return "LLM_MODEL is missing in .env. Set a model name and restart the backend"
        return None

settings = Settings()
