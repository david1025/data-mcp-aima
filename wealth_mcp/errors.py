class ServiceError(Exception):
    def __init__(self, code: str, message: str, status: int = 422, **extra):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.extra = extra

    def body(self) -> dict:
        payload = {"code": self.code, "message": self.message}
        payload.update(self.extra)
        return payload
