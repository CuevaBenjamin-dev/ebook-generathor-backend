class UserFacingError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


OPENAI_NOT_CONFIGURED_MESSAGE = (
    "OpenAI no está configurado. Completa backend/.env con OPENAI_API_KEY y OPENAI_MODEL."
)


class OpenAIConfigurationError(UserFacingError):
    def __init__(self) -> None:
        super().__init__(OPENAI_NOT_CONFIGURED_MESSAGE, status_code=400)

