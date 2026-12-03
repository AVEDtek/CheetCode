"""Characterization tests: room creation, joining, leaving and malformed input."""
import re
import urllib.request

from support.game import NAMES, make_lobby, start_game


async def test_create_room_returns_six_char_code(server, connect):
    host = await connect(server, "alice")
    await host.send("create-room", playerId="alice")

    msg = await host.expect("room-created")
    assert re.fullmatch(r"[A-Z0-9]{6}", msg["roomId"])
    assert msg["playerId"] == "alice"
    assert (msg["minPlayers"], msg["maxPlayers"]) == (3, 5)


async def test_join_room_sends_player_list_and_broadcasts_update(server, connect):
    room_id, (host,) = await make_lobby(connect, server, 1)
    bob = await connect(server, "bob")

    await bob.send("join-room", roomId=room_id, playerId="bob")

    joined = await bob.expect("room-joined")
    assert joined == {"type": "room-joined", "roomId": room_id, "playerId": "bob",
                      "playerList": ["alice", "bob"], "minPlayers": 3, "maxPlayers": 5}
    assert (await host.expect("room-players-update"))["playerList"] == ["alice", "bob"]
    assert (await bob.expect("room-players-update"))["playerList"] == ["alice", "bob"]


async def test_join_unknown_room_is_rejected(server, connect):
    bob = await connect(server, "bob")
    await bob.send("join-room", roomId="NOPE00", playerId="bob")
    assert (await bob.expect("unable-to-join"))["errorMessage"] == "Room does not exist"


async def test_join_with_taken_username_is_rejected(server, connect):
    room_id, _ = await make_lobby(connect, server, 2)
    dup = await connect(server, "bob2")
    await dup.send("join-room", roomId=room_id, playerId="bob")
    assert (await dup.expect("unable-to-join"))["errorMessage"] == "Username already taken in room"


async def test_sixth_player_is_rejected(server, connect):
    room_id, _ = await make_lobby(connect, server, 5)
    extra = await connect(server, NAMES[5])
    await extra.send("join-room", roomId=room_id, playerId=NAMES[5])
    assert (await extra.expect("unable-to-join"))["errorMessage"] == "Room is full"


async def test_join_after_game_started_is_rejected(server, connect):
    game = await start_game(connect, server, 3)

    late = await connect(server, "dave")
    await late.send("join-room", roomId=game.room_id, playerId="dave")
    assert (await late.expect("unable-to-join"))["errorMessage"] == "Game in progress"


async def test_leave_room_broadcasts_remaining_players(server, connect):
    room_id, (host, bob, _carol) = await make_lobby(connect, server, 3)

    await bob.send("leave-room", roomId=room_id, playerId="bob")

    update = await host.expect("room-players-update")
    while update["playerList"] != ["alice", "carol"]:  # skip updates from earlier joins
        update = await host.expect("room-players-update")
    assert update["playerList"] == ["alice", "carol"]


async def test_closing_the_socket_in_lobby_acts_like_leave(server, connect):
    _room_id, (host, bob) = await make_lobby(connect, server, 2)

    await bob.close()

    update = await host.expect("room-players-update")
    while update["playerList"] != ["alice"]:
        update = await host.expect("room-players-update")


async def test_room_is_deleted_when_last_player_leaves(server, connect):
    room_id, (host,) = await make_lobby(connect, server, 1)
    await host.send("leave-room", roomId=room_id, playerId="alice")
    await host.collect(0.2)

    bob = await connect(server, "bob")
    await bob.send("join-room", roomId=room_id, playerId="bob")
    assert (await bob.expect("unable-to-join"))["errorMessage"] == "Room does not exist"


async def test_start_game_needs_three_players(server, connect):
    room_id, (host, _) = await make_lobby(connect, server, 2)
    await host.send("start-game", roomId=room_id)
    assert await host.expect("error") == {
        "type": "error", "code": "not-enough-players", "message": "Need at least 3 players to start"}


async def test_start_game_twice_is_rejected(server, connect):
    game = await start_game(connect, server, 3)
    await game.send("alice", "start-game")
    error = await game["alice"].expect("error")
    assert error["code"] == "already-started"


async def test_join_is_case_insensitive_about_the_room_code(server, connect):
    room_id, _ = await make_lobby(connect, server, 1)
    bob = await connect(server, "bob")
    await bob.send("join-room", roomId=room_id.lower(), playerId="bob")
    assert (await bob.expect("room-joined"))["roomId"] == room_id


async def test_username_is_trimmed(server, connect):
    room_id, _ = await make_lobby(connect, server, 1)
    bob = await connect(server, "bob")
    await bob.send("join-room", roomId=room_id, playerId="  bob ")
    assert (await bob.expect("room-joined"))["playerId"] == "bob"


async def test_overlong_username_is_rejected(server, connect):
    room_id, _ = await make_lobby(connect, server, 1)
    bob = await connect(server, "bob")
    await bob.send("join-room", roomId=room_id, playerId="b" * 21)
    msg = await bob.expect("unable-to-join")
    assert msg["errorMessage"] == "Username must be at most 20 characters"


async def test_create_room_with_blank_username_is_rejected(server, connect):
    c = await connect(server)
    await c.send("create-room", playerId="   ")
    assert (await c.expect("error"))["code"] == "invalid-username"


async def test_host_leaving_passes_host_to_next_player(server, connect):
    room_id, (alice, bob, _carol, _dave) = await make_lobby(connect, server, 4)
    await alice.send("leave-room", roomId=room_id, playerId="alice")
    await bob.collect(0.2)

    await bob.send("start-game", roomId=room_id)
    assert (await bob.expect("game-started"))["playerList"]


# --- Malformed input: the server replies with a JSON error and keeps the connection open.

async def test_invalid_json_gets_error(server, connect):
    c = await connect(server)
    await c.send_raw("{not json")
    assert await c.expect("error") == {"type": "error", "code": "invalid-json", "message": "Invalid JSON"}


async def test_non_object_json_gets_error(server, connect):
    c = await connect(server)
    await c.send_raw("[1, 2]")
    assert (await c.expect("error"))["code"] == "invalid-message"


async def test_missing_type_gets_error(server, connect):
    c = await connect(server)
    await c.send_raw('{"roomId": "X"}')
    assert (await c.expect("error"))["message"] == "Missing message type"


async def test_unknown_type_gets_error(server, connect):
    c = await connect(server)
    await c.send("explode")
    assert (await c.expect("error"))["message"] == "Unknown message type: explode"


async def test_missing_field_gets_error(server, connect):
    c = await connect(server)
    await c.send("join-room", playerId="bob")
    error = await c.expect("error")
    assert error["code"] == "invalid-message" and "roomId" in error["message"]


async def test_game_action_outside_a_room_gets_error(server, connect):
    c = await connect(server)
    await c.send("set-ready", roomId="ABCDEF", playerId="bob")
    assert (await c.expect("error"))["code"] == "not-in-room"


async def test_connection_survives_malformed_input(server, connect):
    c = await connect(server, "alice")
    await c.send_raw("{not json")
    await c.expect("error")
    await c.send("create-room", playerId="alice")
    await c.expect("room-created")


def test_healthz_answers_plain_http(server):
    """The host's health check gets 200 over plain HTTP, without a WebSocket handshake."""
    url = server.replace("ws://", "http://") + "/healthz"
    with urllib.request.urlopen(url, timeout=5) as response:
        assert response.status == 200
        assert response.read() == b"ok\n"
