"""Persistent per-user long-term memory and RL-style preference learning."""

from __future__ import annotations

import json
import re
import sqlite3
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

_STOP_NAMES = {
    "later", "back", "tomorrow", "today", "maybe", "please", "sir", "madam",
    "a", "an", "the", "by", "on", "at", "in", "it", "this", "that", "here",
}

_STYLE_NAMES = ("concise", "detailed", "step_by_step", "code_first")


class LongTermMemoryStore:
    """Stores long-term user facts and RL contextual-bandit style preferences."""

    def __init__(self, db_path: str = "data/long_term_memory.db") -> None:
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS user_long_term_memory (
                    user_id TEXT PRIMARY KEY,
                    preferred_name TEXT DEFAULT '',
                    facts_json TEXT DEFAULT '[]',
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS user_preference_weights (
                    user_id TEXT NOT NULL,
                    style TEXT NOT NULL,
                    q_value REAL DEFAULT 0.0,
                    pulls INTEGER DEFAULT 0,
                    PRIMARY KEY (user_id, style)
                )
                """
            )
            conn.commit()

    def get_user_memory(self, user_id: str) -> Dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT preferred_name, facts_json FROM user_long_term_memory WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        if not row:
            return {"preferred_name": "", "facts": []}
        try:
            facts = json.loads(row["facts_json"] or "[]")
        except Exception:
            facts = []
        return {"preferred_name": row["preferred_name"] or "", "facts": facts}

    def set_preferred_name(self, user_id: str, preferred_name: str) -> Dict[str, Any]:
        """Explicitly set the user's preferred nickname in long-term memory."""
        clean_name = preferred_name.strip()[:40]
        mem = self.get_user_memory(user_id)
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO user_long_term_memory (user_id, preferred_name, facts_json)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    preferred_name = excluded.preferred_name,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (user_id, clean_name, json.dumps(mem["facts"])),
            )
            conn.commit()
        return {"preferred_name": clean_name, "facts": mem["facts"]}

    def extract_and_save(self, user_id: str, text: str, previous_assistant_msg: str = "") -> Dict[str, Any]:
        """Extract preferred name ('call me Hasta' or reply to nickname prompt) and explicit facts."""
        mem = self.get_user_memory(user_id)
        preferred_name = mem["preferred_name"]
        facts: List[str] = list(mem["facts"])

        name_match = re.search(
            r"\b(?:call\s+me|my\s+name\s+is)\s+(?:by\s+)?([A-Za-z][A-Za-z0-9_-]{1,24})\b",
            text,
            re.IGNORECASE,
        )
        if name_match:
            candidate = name_match.group(1).strip()
            if candidate.lower() not in _STOP_NAMES:
                preferred_name = candidate
        elif previous_assistant_msg and re.search(
            r"(?:what\s+would\s+you\s+like\s+me\s+to\s+call\s+you|new\s+nickname|prefer\s+to\s+be\s+called)",
            previous_assistant_msg,
            re.IGNORECASE,
        ):
            clean_reply = text.strip().strip(".,!?\"'")
            if re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,24}", clean_reply) and clean_reply.lower() not in _STOP_NAMES:
                preferred_name = clean_reply.capitalize() if clean_reply.islower() else clean_reply

        rem_match = re.search(r"\bremember\s+(?:that\s+)?(.{4,140})", text, re.IGNORECASE)
        if rem_match:
            fact = rem_match.group(1).strip().rstrip(".")
            if fact and fact not in facts:
                facts = (facts + [fact])[-15:]

        # Extract user background / graduation / project / skill facts for per-user LTM
        bg_patterns = [
            r"\b(pursuing\s+[A-Za-z0-9\s./-]{2,40}|graduat(?:ing|e)\s+(?:in\s+)?[A-Za-z0-9\s]{3,25})\b",
            r"\b(my\s+(?:skills?|projects?|background)\s+(?:are|is|include)\s+[^.!?\n]{4,120})\b",
        ]
        for pat in bg_patterns:
            m_bg = re.search(pat, text, re.IGNORECASE)
            if m_bg:
                fact = m_bg.group(1).strip().rstrip(".")
                if fact and fact not in facts:
                    facts = (facts + [fact])[-15:]

        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO user_long_term_memory (user_id, preferred_name, facts_json)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    preferred_name = excluded.preferred_name,
                    facts_json = excluded.facts_json,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (user_id, preferred_name, json.dumps(facts)),
            )
            conn.commit()

        return {"preferred_name": preferred_name, "facts": facts}

    def record_feedback(self, user_id: str, style: str, reward: float, alpha: float = 0.35) -> float:
        """Update Q-value for a response style using incremental RL update."""
        style_key = style if style in _STYLE_NAMES else "concise"
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT q_value, pulls FROM user_preference_weights WHERE user_id = ? AND style = ?",
                (user_id, style_key),
            ).fetchone()
            old_q = float(row["q_value"]) if row else 0.0
            pulls = int(row["pulls"]) if row else 0
            new_q = old_q + alpha * (float(reward) - old_q)
            conn.execute(
                """
                INSERT INTO user_preference_weights (user_id, style, q_value, pulls)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, style) DO UPDATE SET
                    q_value = excluded.q_value,
                    pulls = excluded.pulls
                """,
                (user_id, style_key, new_q, pulls + 1),
            )
            conn.commit()
        return new_q

    def get_preferred_style(self, user_id: str) -> Optional[str]:
        """Return the highest-reward learned style for this user, if any."""
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT style FROM user_preference_weights
                WHERE user_id = ? AND pulls > 0
                ORDER BY q_value DESC, pulls DESC
                LIMIT 1
                """,
                (user_id,),
            ).fetchone()
        return str(row["style"]) if row else None

    def build_memory_prompt(self, user_id: str, fallback_name: str = "") -> str:
        """Format long-term memory and learned RL preference into a system instruction."""
        mem = self.get_user_memory(user_id)
        style = self.get_preferred_style(user_id)
        parts: List[str] = []
        active_name = mem["preferred_name"] or fallback_name.strip()
        if active_name:
            parts.append(
                f"The user's name/nickname is '{active_name}'. Address them naturally as {active_name} (e.g., 'Yeah, {active_name}') and state '{active_name}' if they ask what their name is."
            )
        if mem["facts"]:
            parts.append("Long-term user facts: " + "; ".join(mem["facts"][-5:]))
        if style:
            parts.append(f"Learned user style preference: {style}.")
        return "\n".join(parts)
