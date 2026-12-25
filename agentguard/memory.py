class SessionMemory:

    def __init__(self):
        self.secrets = set()

    def remember(self, secret):
        self.secrets.add(secret)

    def contains(self, text):
        return any(secret in text for secret in self.secrets)

