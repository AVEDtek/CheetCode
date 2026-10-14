"""WebSocket transport: one Session per connection, parse → dispatch → reply.

A player's identity is bound to their connection when they create or join a
room. Messages can't act on behalf of anyone else, whatever `playerId` they carry.
"""
import logging
from dataclasses import dataclass
from typing import Optional

import websockets

from cheetcode import protocol as p
from cheetcode.config import Settings
from cheetcode.game.state import GameError
from cheetcode.rooms import Connection, JoinRejected, Room, RoomRegistry

log = logging.getLogger(__name__)

RESERVED_NAMES = {"system"}


@dataclass
class Session:
    room: Optional[Room] = None
    player_id: Optional[str] = None


class Server:
    def __init__(self, settings: Settings, registry: RoomRegistry):
        self._settings = settings
        self._registry = registry

    async def handle(self, ws: Connection) -> None:
        session = Session()
        try:
            async for raw in ws:  # type: ignore[attr-defined]
                try:
                    await self._dispatch(ws, session, p.parse_inbound(raw))
                except (p.ProtocolError, GameError) as e:
                    await ws.send(p.ServerError(code=e.code, message=e.message).to_json())
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            await self._leave(session)

    async def _dispatch(self, ws: Connection, session: Session, msg: p.InboundMessage) -> None:
        if isinstance(msg, p.CreateRoom):
            await self._create_room(ws, session, msg.player_id)
        elif isinstance(msg, p.JoinRoom):
            await self._join_room(ws, session, msg.room_id, msg.player_id)
        elif isinstance(msg, p.LeaveRoom):
            self._require_room(session)
            await self._leave(session)
        else:
            room, player_id = self._require_room(session)
            if isinstance(msg, p.StartGame):
                await room.start_game(player_id)
            elif isinstance(msg, p.SetReady):
                await room.set_ready(player_id)
            elif isinstance(msg, p.NewCode):
                await room.edit_code(player_id, msg.code)
            elif isinstance(msg, p.RunTests):
                await room.run_tests(player_id, ws)
            elif isinstance(msg, p.SendMessage):
                await room.send_chat(player_id, msg.message, msg.timestamp)
            elif isinstance(msg, p.CastVote):
                await room.cast_vote(player_id, msg.voted_id)

    async def _create_room(self, ws: Connection, session: Session, name: str) -> None:
        name = self._validate_username(name)
        await self._leave(session)  # one room per connection
        room = self._registry.create()
        await room.join(name, ws, creating=True)
        session.room, session.player_id = room, name

    async def _join_room(self, ws: Connection, session: Session, room_id: str, name: str) -> None:
        try:
            name = self._validate_username(name)
            room = self._registry.get(room_id)
            if room is None:
                raise JoinRejected("Room does not exist")
            await self._leave(session)  # one room per connection
            await room.join(name, ws)
        except (JoinRejected, GameError) as e:
            message = e.message if isinstance(e, GameError) else str(e)
            await ws.send(p.UnableToJoin(error_message=message).to_json())
            return
        session.room, session.player_id = room, name

    async def _leave(self, session: Session) -> None:
        room, player_id = session.room, session.player_id
        session.room = session.player_id = None
        if room is not None and player_id is not None:
            await room.leave(player_id)
            await self._registry.discard_if_empty(room)

    def _validate_username(self, name: str) -> str:
        name = name.strip()
        if not name:
            raise GameError("invalid-username", "Username cannot be empty")
        if len(name) > self._settings.max_username_length:
            raise GameError("invalid-username",
                            f"Username must be at most {self._settings.max_username_length} characters")
        if name.lower() in RESERVED_NAMES:
            raise GameError("invalid-username", f"The username '{name}' is reserved")
        return name

    @staticmethod
    def _require_room(session: Session) -> tuple[Room, str]:
        if session.room is None or session.player_id is None:
            raise GameError("not-in-room", "You are not in a room")
        return session.room, session.player_id
