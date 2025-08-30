import asyncio
import logging
from typing import Dict
from uuid import UUID

from telethon import events
from telethon.tl.custom.message import Message

from app.models import UserChannel
from tasks import send_vacancy_to_main_service
from app.utils import parse_vacancy
from app.storage import storage
from utils import SingletonMeta

logger = logging.getLogger(__name__)

type UserID = UUID
type RanClients = Dict[UserID, asyncio.Task]
type UserChannels = Dict[UserID, list[UserChannel]]
# Coordinates: TypeAlias = list[tuple[float, float]]


class ClientManager(metaclass=SingletonMeta):
    def __init__(self):
        self._monitoring_tasks: RanClients = {}
        self._monitored_channels: UserChannels = {}

    async def start_monitoring(self, user_id: UUID, channels: list[UserChannel]):
        client = storage.get_active_client(user_id)
        self._monitored_channels[user_id] = channels

        @client.on(events.NewMessage(chats=[c.telegram_id for c in channels]))
        async def message_handler(event: Message):
            await self._process_new_message(user_id, event)

        self._monitoring_tasks[user_id] = asyncio.create_task(client.run_until_disconnected())
        logger.info(f"Started monitoring channels for user {user_id}")

    async def stop_monitoring(self, user_id: UUID):
        if task := self._monitoring_tasks.get(user_id):
            task.cancel()
            del self._monitoring_tasks[user_id]
            logger.info(f"Stopped monitoring channels for user {user_id}")

        # try:
        #     client = storage.get_active_client(user_id)
        # except KeyError as e:
        #     logger.error("Client with user_id %s not found in active clients.", user_id)
        #     raise NotFoundClientException(str(e))

        if client := storage.get_active_client(user_id, raise_exc=False):
            session_data = await client.session.save()
            await client.disconnect()
            # TODO: storage.remove_active_client(user_id)

    @staticmethod
    async def _process_new_message(user_id: UUID, event: Message):
        vacancy = parse_vacancy(event)
        if vacancy:
            logger.info(
                f"New vacancy: {vacancy.get("id")} from channel {event.chat_id} for user {user_id}")
            await send_vacancy_to_main_service.delay(user_id=str(user_id), vacancy=vacancy)

    async def get_vacancies_from_channels(self, user_id: UUID, limit: int = 20):
        client = storage.get_active_client(user_id)
        channels = self._monitored_channels.get(user_id, [])
        vacancies = []

        for channel in channels:
            async for message in client.iter_messages(channel.telegram_id, limit=limit):
                data = parse_vacancy(message)
                if data:
                    vacancies.append(data)

        return vacancies


client_manager = ClientManager()
