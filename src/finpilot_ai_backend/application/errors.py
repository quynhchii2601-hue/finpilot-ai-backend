class ServiceUnavailable(Exception):
    """A required service has not been configured or is unavailable."""


class AIProviderError(Exception):
    """Upstream provider failure; never expose raw provider responses."""


class AIProviderTimeout(AIProviderError):
    pass
