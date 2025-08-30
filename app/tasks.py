from celery import Celery
import aiohttp
import asyncio
import logging

from app.config import settings

celery_app = Celery(
    "vacancy_worker",
    broker="amqp://guest:guest@localhost:5672//",
    # backend="redis://localhost:6379/0",
)

logger = logging.getLogger(__name__)


@celery_app.task
def send_vacancy_to_main_service(user_id: str, vacancy: dict) -> None:
    """
    Celery task: send vacancy to the main service.
    """
    asyncio.run(_send_async(user_id, vacancy))


@celery_app.task
def send_encrypted_session_task(user_id: str, encrypted_session_data: str):
    """
    Celery task to send the encrypted session data to the storage service.
    """
    asyncio.run(_send_encrypted_session(user_id, encrypted_session_data))


async def _send_async(user_id: str, vacancy: dict) -> None:
    """
    Send the vacancy to the main service asynchronously.
    """
    url = f"{settings.MAIN_SERVICE_URL}/api/v1/vacancies"
    headers = {
        "X-API-Key": settings.MAIN_SERVICE_API_KEY,
        "Content-Type": "application/json",
    }

    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(url, json={"user_id": user_id, "vacancy": vacancy}, headers=headers) as resp:
                if resp.status == 200:
                    logger.info(f"Vacancy {vacancy['id']} successfully sent to the main service for user {user_id}")
                else:
                    text = await resp.text()
                    logger.warning(
                        f"Failed to send vacancy {vacancy['id']} to the main service "
                        f"for user {user_id}: {resp.status} - {text}")
        except Exception as e:
            logger.exception(
                f"Error sending vacancy {vacancy['id']} to the main service for user {user_id}: {e}"
            )


async def _send_encrypted_session(user_id: str, encrypted_session_data: str) -> None:
    """
    Send the encrypted session data to the storage service.
    """
    url = f"{settings.MAIN_SERVICE_URL}/store_session/{user_id}"
    headers = {
        "X-API-Key": settings.MAIN_SERVICE_API_KEY,
        "Content-Type": "application/json",
    }

    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(url, json={"session_data": encrypted_session_data}, headers=headers) as response:
                if response.status != 200:
                    text = await response.text()
                    logger.error(
                        f"Failed to send session data for user {user_id}: {response.status} - {text}"
                    )
                else:
                    logger.info(f"Session data for user {user_id} has been sent successfully.")
        except Exception as e:
            logger.exception(f"Error sending session data for user {user_id}: {e}")