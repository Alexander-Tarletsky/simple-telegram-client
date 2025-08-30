import logging
from asyncio import Lock
from typing import Any
from telethon.tl.custom.message import Message

logger = logging.getLogger(__name__)


async def send_welcome_message(client, user="me") -> None:
    """
    Send a welcome message to the user.
    """
    await client.send_message(
        user,
        "Welcome to the Vacancy Collector Application! "
        "You are successfully connected.",
    )


async def get_user_info(client, user_id, raise_exc=False) -> Any | None:
    """
    Retrieve basic user information.
    """
    me = await client.get_me()
    if not me:
        logger.error("Failed to retrieve basic info for user %s", user_id)
        if raise_exc:
            raise Exception("Failed to retrieve user information.")
        return None

    return me


def perse_user_info(user_info: Any) -> dict:
    """
    Parse user information into a dictionary.
    """
    return {
        'id': user_info.id,
        'username': user_info.username,
        'phone': user_info.phone,
        'first_name': user_info.first_name,
        'last_name': user_info.last_name,
        'is_bot': user_info.bot,
        'is_verified': user_info.verified,
    }


def parse_vacancy(message: Message) -> dict:
    return {
        'id': message.id,
        'text': message.raw_text,
        'date': message.date.isoformat(),
        'media': bool(message.media)
    }


class SingletonMeta(type):
    """
    There is a thread-safe implementation of Singleton Metaclass.
    """

    _instances = {}
    _lock: Lock = Lock()

    def __call__(cls, *args, **kwargs) -> object:  # NOQA: ANN002
        with cls._lock:
            if cls not in cls._instances:
                instance = super().__call__(*args, **kwargs)
                cls._instances[cls] = instance

        return cls._instances[cls]