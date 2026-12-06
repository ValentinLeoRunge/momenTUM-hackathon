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
    llm_provider = os.getenv("LLM_PROVIDER", "openai")
    llm_model = os.getenv("LLM_MODEL", "")
    planner_mode = os.getenv("PLANNER_MODE", "live")

settings = Settings()
