class ServiceError(Exception):
    """Erro de regra de negócio, convertido em resposta HTTP em app.main."""

    status_code = 400

    def __init__(self, detail: str, headers: dict[str, str] | None = None):
        super().__init__(detail)
        self.detail = detail
        self.headers = headers


class InvalidCredentialsError(ServiceError):
    status_code = 401


class ForbiddenError(ServiceError):
    status_code = 403


class NotFoundError(ServiceError):
    status_code = 404


class ConflictError(ServiceError):
    status_code = 409


class InvalidPasswordError(ServiceError):
    status_code = 422


class TooManyAttemptsError(ServiceError):
    status_code = 429
