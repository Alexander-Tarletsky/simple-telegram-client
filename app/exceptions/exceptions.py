from fastapi import HTTPException
from starlette import status


class BaseCustomAppException(Exception):
    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or "An error occurred."
        super().__init__(self.detail)


class AuthTelegramException(HTTPException):
    def __init__(self, msg: str | None = None, phone_code_hash: str | None = None) -> None:
        headers = {"X-Telegram-Code-Hash": phone_code_hash} if phone_code_hash else {}
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=msg or "Unauthorized access.",
            headers=headers
        )


class NotFoundClientException(HTTPException):
    def __init__(self, msg: str | None = None) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=msg or "User client not found."
        )
