class Limiter:
    def __init__(self, limit, window):
        raise NotImplementedError

    def allow(self, key, now):
        raise NotImplementedError
