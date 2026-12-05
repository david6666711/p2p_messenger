"""Application event schema; independent of the v1 UDP wire protocol."""
from enum import Enum
from dataclasses import dataclass
import uuid
import json
import time

class Traffic(str, Enum):
    CHAT = "chat.message"
    POST = "wall.post"
    COMMENT = "wall.comment"
    REACTION = "wall.reaction"
    PROFILE = "profile.update"
    MEDIA = "media.metadata"
    PRESENCE = "presence"
    SYNC = "sync.request"
    RECEIPT = "delivery.receipt"
    NOTICE = "system.notice"

@dataclass(frozen=True)
class Event:
    kind: Traffic
    text: str
    event_id: str
    created_at: int

    @classmethod
    def new(cls, kind, text):
        if not isinstance(text, str) or not text.strip() or len(text.encode("utf-8")) > 8192:
            raise ValueError("Text must contain 1–8192 UTF-8 bytes")
        return cls(Traffic(kind), text, uuid.uuid4().hex, int(time.time()))

    def serialize(self):
        return json.dumps({"v": 2, "kind": self.kind.value, "id": self.event_id,
                           "created_at": self.created_at, "text": self.text},
                          ensure_ascii=False, separators=(",", ":"))
