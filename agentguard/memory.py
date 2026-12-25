import time


class SessionMemory:

    def __init__(
        self,
        max_secrets=1000,
        max_bytes=1_000_000,
        ttl_seconds=3600
    ):
        if not isinstance(max_secrets, int) or isinstance(max_secrets, bool):
            raise TypeError("max_secrets must be an integer")

        if max_secrets <= 0:
            raise ValueError("max_secrets must be positive")

        if not isinstance(max_bytes, int) or isinstance(max_bytes, bool):
            raise TypeError("max_bytes must be an integer")

        if max_bytes <= 0:
            raise ValueError("max_bytes must be positive")

        if not isinstance(ttl_seconds, (int, float)) or isinstance(ttl_seconds, bool):
            raise TypeError("ttl_seconds must be a number")

        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")

        self.secrets = set()
        self.max_secrets = max_secrets
        self.max_bytes = max_bytes
        self.total_bytes = 0

        self.ttl_seconds = ttl_seconds
        self.created_at = time.monotonic()

    def _check_expiration(self):
        if time.monotonic() - self.created_at >= self.ttl_seconds:
            self.secrets.clear()
            self.total_bytes = 0
            return True
        return False

    def is_expired(self):
        return self._check_expiration()

    def remember(self, secret):
        if self._check_expiration():
            raise RuntimeError("Session has expired")

        if not isinstance(secret, str):
            raise TypeError("secret must be a string")

        if not secret:
            raise ValueError("secret must not be empty")

        if secret in self.secrets:
            return

        secret_bytes = len(secret.encode("utf-8"))

        if len(self.secrets) >= self.max_secrets:
            raise RuntimeError("Session memory limit reached")

        if self.total_bytes + secret_bytes > self.max_bytes:
            raise RuntimeError("Session memory limit reached")

        self.secrets.add(secret)
        self.total_bytes += secret_bytes

    def contains(self, text):
        if self._check_expiration():
            return False

        if not isinstance(text, str):
            raise TypeError("text must be a string")

        return any(secret in text for secret in self.secrets)

    def clear(self):
        self.secrets.clear()
        self.total_bytes = 0
        self.created_at = time.monotonic()
