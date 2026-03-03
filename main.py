"""
PersonaPlex — Root Entry Point
Run: python main.py  OR  uvicorn main:app --reload
"""
import uvicorn
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from src.api.main import app as voice_app
from src.telephony.twilio_handler import router as twilio_router

# Resolve paths relative to this file — works regardless of where script is called from
BASE_DIR = Path(__file__).parent
FRONTEND_DIR = BASE_DIR / "frontend"
INDEX_FILE = FRONTEND_DIR / "index.html"

# Mount sub-app routes
voice_app.include_router(twilio_router)

# Serve frontend static files
voice_app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

@voice_app.get("/")
async def index():
    return FileResponse(str(INDEX_FILE))

app = voice_app

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
