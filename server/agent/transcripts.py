import re
import sqlite3
import uuid
from backend.db import DB_PATH
from pipecat.frames.frames import Frame, TranscriptionFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor



def redact(text: str) -> str:
    # Hide phone numbers and PINs (3 or more digits, even if spaced out)
    return re.sub(r"\d(?:[\s,.\-]*\d){2,}", "[digits]", text)


class TranscriptLogger(FrameProcessor):
    def __init__(self):
        super().__init__()
        self.call_id = uuid.uuid4().hex[:8]
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS transcripts ("
                "id INTEGER PRIMARY KEY, call_id TEXT, role TEXT, text TEXT, "
                "created_at TEXT DEFAULT CURRENT_TIMESTAMP)"
            )

    def log_turn(self, role: str, text: str | None):
        if not text:
            return
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                "INSERT INTO transcripts (call_id, role, text) VALUES (?, ?, ?)",
                (self.call_id, role, redact(text.strip())),
            )

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, TranscriptionFrame):
            self.log_turn("user", frame.text)
        await self.push_frame(frame, direction)  # always pass the frame on