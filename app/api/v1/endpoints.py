import logging
from uuid import UUID

from fastapi import APIRouter, Depends
from starlette import status
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError
from telethon.sessions import StringSession

from app.config import settings
from app.dependencies.auth import verify_api_key
from app.exceptions.exceptions import AuthTelegramException, NotFoundClientException
from app.models import Connection, AuthRequest, APIResponse, User
from app.security.crypto import decrypt_session, encrypt_session
from app.storage import storage
from app.utils import send_welcome_message, get_user_info
from tasks import send_encrypted_session_task

logger = logging.getLogger(__name__)


router = APIRouter(dependencies=[Depends(verify_api_key)])

@router.post("/connect", response_model=APIResponse)
async def connect(connection: Connection) -> dict:
    """
    Connect to Telegram using the provided session data and user information.
    If the user is not authorized, send a code request to their phone.
    """
    user = connection.user

    # Decrypt the session data
    session_data = decrypt_session(connection.session_data)

    client = get_or_create_tg_client(session_data, user)

    storage.add_unauthorized_client(user.id, client)
    logger.info("Client for user %s has been added to unauthorized clients.", user.id)

    await client.connect()

    # Check if the client is already authorized
    await check_client_authorized(client, user, force_auth=True)

    # TODO: Perhaps we should check if the user has 2FA enabled here

    # Retrieve user information
    await get_user_info(client, user.id, raise_exc=True)
    logger.info("User: %s is authorized and connected with telegram.", user.id)

    # Move the client to the authorized clients storage
    await move_client_to_active(user.id)
    logger.info("User %s is authorized and connected.", user.id)

    # Run the client until disconnected
    await client_manager.start_monitoring(user.id, connection.user.channels)

    # Return a successful response
    return {
        "status_code": status.HTTP_200_OK,
        "message": "Client is authorized and connected.",
        "data": {},
    }


@router.post("/authorize_client", response_model=APIResponse)
async def authorize_client(auth: AuthRequest) -> dict:
    """
    Authorize a client using the code sent to the user's phone and the 2FA password if required.
    """
    try:
        client = storage.get_unauthorized_client(auth.user_id)
    except KeyError as e:
        logger.error("Client with user_id %s not found in unauthorized clients.", auth.user_id)
        raise NotFoundClientException(str(e))

    tfa_password = {"password": auth.tfa_password or {}}  # Use an empty dict if no password is provided

    try:
        logger.info("Authorizing user %s with phone %s", auth.user_id, auth.phone)
        await client.sign_in(
            phone=auth.phone,
            code=auth.code,  # Code received from the user phone
            phone_code_hash=auth.phone_code_hash,  # Optional phone code hash
            **tfa_password,
        )
    except SessionPasswordNeededError as e:
        logger.info("2FA password required for user %s with phone %s", auth.user_id, auth.phone)
        raise e
    else:
        logger.info(
            "User %s is authorized with phone %s", auth.user_id, auth.phone
        )

    # Check getting user information
    await get_user_info(client, auth.user_id, raise_exc=True)
    logger.info("User: %s is authorized and connected with telegram.", auth.user_id)

    # Send a welcome message to the user
    await send_welcome_message(client)
    logger.info("Welcome message sent to user %s with phone %s", auth.user_id, auth.phone)

    # Move the client to the authorized clients storage
    await move_client_to_active(auth.user_id)
    logger.info("User %s is authorized and connected.", auth.user_id)

    # Run the client until disconnected
    await client_manager.start_monitoring(auth.user_id, auth.user.channels)

    # Return a successful response
    return {
        "status_code": status.HTTP_200_OK,
        "message": "Client is authorized and connected.",
        "data": {},
    }


@router.post("/disconnect/{user_id}", response_model=APIResponse)
async def disconnect(user_id: UUID) -> dict:
    """
    Disconnect the client associated with the given user_id.
    """
    # try:
    #     client = storage.get_active_client(user_id)
    # except KeyError as e:
    #     logger.error("Client with user_id %s not found in active clients.", user_id)
    #     raise NotFoundClientException(str(e))

    # await client.disconnect()


    # session_data = await client.session.save()
    await send_encrypted_session_task(str(user_id), encrypt_session(session_data))
    logger.info("Session data for user %s has been sent to the storage service.", user_id)

    storage.remove_active_client(user_id)

    logger.info("User %s has been disconnected from Telegram.", user_id)
    return {
        "status_code": status.HTTP_200_OK,
        "message": "User %s has been disconnected." % user_id,
        "data": {},
    }


async def move_client_to_active(user_id: UUID):
    """
    Move the client associated with the given user_id from unauthorized to active clients.
    """
    try:
        storage.move_client_to_active(user_id)
    except KeyError:
        logger.error("Client with user_id %s not found in unauthorized clients.", user_id)
        raise NotFoundClientException(f"Client with user_id {user_id} not found.")
    else:
        logger.info("Client for user: %s has successfully connected.", user_id)


def get_or_create_tg_client(session_data: str, user: User) -> TelegramClient:
    """
    Get or create a TelegramClient instance based on the session data.
    If the client already exists in storage, return it; otherwise, create a new one.
    """
    if storage.get_active_client(user.id, raise_exc=False):
        raise Exception("Client is already active for this user.")

    client = storage.get_unauthorized_client(user.id, raise_exc=False)
    if client:
         return client

    return TelegramClient(
        session=StringSession(session_data),
        api_id=settings.TG_API_ID,
        api_hash=settings.TG_API_HASH,
        base_logger=logging.getLogger("TelegramClient-User-%s" % user.id)
    )


async def check_client_authorized(
    client: TelegramClient, user: User, force_auth: bool = False,
) -> bool:
    """
    Check if the client is authorized. If the user is not authorized and force_auth is True,
    send a code request to the user's phone and raise an exception.
    """
    if await client.is_user_authorized():
        logger.info("User %s is already authorized with Telegram.", user.id)
        return True

    elif force_auth:
        # If the user is not authorized and force_auth is True
        logger.info(
            "User %s is not authorized. Sending code request "
            "to phone %s", user.id, user.phone
        )
        sent_code = await client.send_code_request(user.phone)

        raise AuthTelegramException(
            "User is not authorized. Code sent to phone.",
            phone_code_hash=sent_code.phone_code_hash,
        )
    else:
        logger.warning("User %s is not authorized with Telegram.", user.id)
        return False
