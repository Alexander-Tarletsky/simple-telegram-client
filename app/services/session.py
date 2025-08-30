import logging

logger = logging.getLogger(__name__)


# @celery_app.task
# def send_encrypted_session_task(user_id: str, encrypted_session_data: str) -> None:
#     """
#     Celery task to send the encrypted session data to the storage service.
#     """
#     asyncio.run(_send_encrypted_session(user_id, encrypted_session_data))
#
#
# async def _send_encrypted_session(user_id: str, encrypted_session_data: str) -> None:
#     """
#     Send the encrypted session data to the storage service.
#     """
#     url = f"{settings.MAIN_SERVICE_URL}/store_session/{user_id}"
#     async with aiohttp.ClientSession() as session:
#         async with session.post(url, json={"session_data": encrypted_session_data}) as response:
#             if response.status != 200:
#                 logger.error("Failed to send session data for user %s: %s", user_id, response.status)
#                 # raise Exception(f"Failed to send session data: {response.status}")
#             return await response.json()