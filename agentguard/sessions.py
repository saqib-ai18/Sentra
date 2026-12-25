import secrets
import threading

from agentguard.guard import process_message
from agentguard.memory import SessionMemory


class SessionManager:

    def __init__(self, max_sessions=1000):
        if not isinstance(max_sessions, int) or isinstance(max_sessions, bool):
            raise TypeError("max_sessions must be an integer")

        if max_sessions <= 0:
            raise ValueError("max_sessions must be positive")

        self.max_sessions = max_sessions
        self._sessions = {}
        self._lock = threading.RLock()

    def create_session(self):
        with self._lock:
            self.cleanup_expired()

            if len(self._sessions) >= self.max_sessions:
                raise RuntimeError("Maximum session limit reached")

            session_id = secrets.token_urlsafe(32)

            while session_id in self._sessions:
                session_id = secrets.token_urlsafe(32)

            self._sessions[session_id] = SessionMemory()

            return session_id

    def process_message(self, session_id, text, direction):
        with self._lock:
            memory = self._get_session(session_id)

            return process_message(text, memory, direction)

    def _get_session(self, session_id):
        if not isinstance(session_id, str) or not session_id:
            raise ValueError("Invalid session ID")

        memory = self._sessions.get(session_id)

        if memory is None:
            raise KeyError("Session not found")

        if memory.is_expired():
            del self._sessions[session_id]
            raise KeyError("Session has expired")

        return memory

    def close_session(self, session_id):
        with self._lock:
            memory = self._get_session(session_id)

            memory.clear()
            del self._sessions[session_id]

    def cleanup_expired(self):
        with self._lock:
            expired_sessions = [
                session_id
                for session_id, memory in self._sessions.items()
                if memory.is_expired()
            ]

            for session_id in expired_sessions:
                del self._sessions[session_id]

            return len(expired_sessions)
