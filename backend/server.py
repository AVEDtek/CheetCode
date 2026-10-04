import asyncio
import websockets
import json
import os
from backend.managers.roomManager import RoomManager
from backend.models.game import GameState

room_manager = RoomManager()

async def handle_disconnect(room_id, player_id):
    if (
        room_id is not None
        and player_id is not None
        and room_manager.room_exists(room_id)
    ):
        room = room_manager.get_room(room_id)
        if room.player_exists(player_id):
            if room.game_started():
                game = room.get_game()
                await game.handle_player_disconnect(player_id)
            else:
                room.remove_player(player_id)

            if room.get_number_of_players() == 0:
                room_manager.remove_room(room_id)
                print("Deleted empty room: " + room_id)
            else:
                response = {
                    "type": "room-players-update",
                    "playerList": room.get_players_ids()
                }
                await room.broadcast(response)
                if room.game_started() and room.get_game().state != GameState.RESULTS:
                    game = room.get_game()
                    response = {
                        "type": "game-players-update",
                        "playerList": game.get_player_ids(),
                        "currentPlayer": game.players[game.current_player_idx].id,
                        "chat": game.get_chat()
                    }
                    await room.broadcast(response)

handlers = {}

def handler(event_type):
    def decorator(func):
        handlers[event_type] = func
        return func
    return decorator

@handler("create-room")
async def handle_create_room(websocket, data):
    try:
        player_id = data["playerId"]
    except KeyError:
        await websocket.send("Missing player ID")
        return

    room_id = room_manager.create_room()
    room = room_manager.get_room(room_id)
    room.add_player(player_id, websocket)

    response = {
        "type": "room-created",
        "roomId": room_id,
        "playerId": player_id
    }
    await websocket.send(json.dumps(response))
    return {
        "roomId": room_id,
        "playerId": player_id
    }

@handler("join-room")
async def handle_join_room(websocket, data):
    try:
        room_id = data["roomId"]
    except KeyError:
        await websocket.send("Missing room ID")
        return
    try:
        player_id = data["playerId"]
    except KeyError:
        await websocket.send("Missing player ID")
        return

    if not room_manager.room_exists(room_id):
        response = {
            "type": "unable-to-join",
            "errorMessage": "Room does not exist"
        }
        await websocket.send(json.dumps(response))
        return

    room = room_manager.get_room(room_id)

    if room.game_started():
        response = {
            "type": "unable-to-join",
            "errorMessage": "Game in progress"
        }
        await websocket.send(json.dumps(response))
        return
    if room.player_exists(player_id):
        response = {
            "type": "unable-to-join",
            "errorMessage": "Username already taken in room"
        }
        await websocket.send(json.dumps(response))
        return
    if room.get_number_of_players() >= 5:
        response = {
            "type": "unable-to-join",
            "errorMessage": "Room is full"
        }
        await websocket.send(json.dumps(response))
        return

    room.add_player(player_id, websocket)

    response = {
        "type": "room-joined",
        "roomId": room_id,
        "playerId": player_id,
        "playerList": room.get_players_ids()
    }
    await websocket.send(json.dumps(response))

    response = {
        "type": "room-players-update",
        "playerList": room.get_players_ids()
    }
    await room.broadcast(response)
    return {
        "roomId": room_id,
        "playerId": player_id
    }

@handler("leave-room")
async def handle_leave_room(websocket, data):
    try:
        room_id = data["roomId"]
    except KeyError:
        await websocket.send("Missing room ID")
        return
    try:
        player_id = data["playerId"]
    except KeyError:
        await websocket.send("Missing player ID")
        return

    if not room_manager.room_exists(room_id):
        await websocket.send("No room found: " + room_id)
        return

    room = room_manager.get_room(room_id)
    if not room.player_exists(player_id):
        await websocket.send("Player not found in room: " + player_id)
        return

    await handle_disconnect(room_id, player_id)

    return {
        "roomId": None,
        "playerId": None
    }

@handler("start-game")
async def handle_start_game(websocket, data):
    try:
        room_id = data["roomId"]
    except KeyError:
        await websocket.send("Missing room ID")
        return

    if not room_manager.room_exists(room_id):
        await websocket.send("No room found: " + room_id)
        return

    room = room_manager.get_room(room_id)

    if room.game_started():
        await websocket.send("Game already started in room: " + room_id)
        return

    if room.get_number_of_players() < 3:
        await websocket.send("Need at least 3 players to start")
        return

    game = room.create_game()
    problem = game.get_problem()
    test_cycle = game.get_test_cycle()

    print("Game in room " + room_id + " started")

    response = {
        "type": "game-started",
        "playerList": game.get_player_ids(),
        "imposterId": game.get_imposter_id(),
        "chat": game.get_chat(),
        "problem": problem,
        "testCycle": test_cycle
    }

    await room.broadcast(response)

@handler("set-ready")
async def handle_set_ready(websocket, data):
    try:
        room_id = data["roomId"]
    except KeyError:
        await websocket.send("Missing room ID")
        return
    try:
        player_id = data["playerId"]
    except KeyError:
        await websocket.send("Missing player ID")
        return

    if not room_manager.room_exists(room_id):
        await websocket.send("No room found: " + room_id)
        return

    room = room_manager.get_room(room_id)
    if not room.game_started():
        await websocket.send("No game running in room")
        return

    game = room.get_game()

    if game.state != GameState.BRIEFING:
        await websocket.send("Not in briefing phase")
        return

    if not room.player_exists(player_id):
        await websocket.send("Player not found in room: " + player_id)
        return

    game.set_ready(player_id)

    response = {
        "type": "player-ready",
        "readyCount": game.get_number_of_ready()
    }
    await room.broadcast(response)

    if game.get_number_of_ready() == room.get_number_of_players():
        await room.broadcast({
            "type": "briefing-over"
        })
        await game.set_coding()

@handler("next-turn")
async def handle_next_turn(websocket, data):
    try:
        room_id = data["roomId"]
    except KeyError:
        await websocket.send("Missing room ID")
        return
    try:
        player_id = data["playerId"]
    except KeyError:
        await websocket.send("Missing player ID")
        return
    try:
        code = data["code"]
    except KeyError:
        await websocket.send("Missing code")
        return

    if not room_manager.room_exists(room_id):
        await websocket.send("No room found: " + room_id)
        return

    room = room_manager.get_room(room_id)
    if not room.game_started():
        await websocket.send("Game not in progress")
        return

    game = room.get_game()

    if game.state != GameState.CODING:
        await websocket.send("Coding not in progress")
        return

    await game.set_next_turn(player_id, code)
    time_manager = game.get_time_manager()

    if time_manager.num_rounds > 0:
        response = {
            "type": "next-turn",
            "currentPlayer": game.players[game.current_player_idx].id,
            "code": code,
            "chat": game.get_chat()
        }
        await room.broadcast(response)

@handler("send-message")
async def handle_send_message(websocket, data):
    try:
        room_id = data["roomId"]
    except KeyError:
        await websocket.send("Missing room ID")
        return
    try:
        player_id = data["playerId"]
    except KeyError:
        await websocket.send("Missing player ID")
        return
    try:
        message = data["message"]
    except KeyError:
        await websocket.send("Missing message")
        return
    try:
        timestamp = data["timestamp"]
    except KeyError:
        await websocket.send("Missing timestamp")
        return

    if not room_manager.room_exists(room_id):
        await websocket.send("No room found: " + room_id)
        return

    room = room_manager.get_room(room_id)
    if not room.game_started():
        await websocket.send("Game not in progress")
        return

    game = room.get_game()
    game.addMessage(player_id, message, timestamp)

    response = {
        "type": "chat-update",
        "chat": game.get_chat()
    }
    await room.broadcast(response)

@handler("new-code")
async def handle_new_code(websocket, data):
    try:
        room_id = data["roomId"]
    except KeyError:
        await websocket.send("Missing room ID")
        return
    try:
        code = data["code"]
    except KeyError:
        await websocket.send("Missing code")
        return

    if not room_manager.room_exists(room_id):
        await websocket.send("No room found: " + room_id)
        return

    room = room_manager.get_room(room_id)
    if not room.game_started():
        await websocket.send("Game not in progress")
        return

    response = {
        "type": "new-code",
        "code": code
    }
    await room.broadcast(response)

@handler("run-test-cycle")
async def handle_run_test_cycle(websocket, data):
    try:
        room_id = data["roomId"]
    except KeyError:
        await websocket.send("Missing room ID")
        return
    try:
        player_id = data["playerId"]
    except KeyError:
        await websocket.send("Missing player ID")
        return
    try:
        code = data["code"]
    except KeyError:
        await websocket.send("Missing code")
        return

    if not room_manager.room_exists(room_id):
        await websocket.send("No room found: " + room_id)
        return

    room = room_manager.get_room(room_id)
    if not room.game_started():
        await websocket.send("Game not in progress")
        return

    game = room.get_game()

    if game.state != GameState.CODING:
        await websocket.send("Coding not in progress")
        return

    results = await asyncio.to_thread(game.run_tests, code)

    if results is None:
        outputs, passed = ["Time Limit Exceeded"] * len(game.get_test_cycle()), [False] * len(game.get_test_cycle())
        response = {
            "type": "test-results",
            "error": True,
            "timeLimitExceeded": True,
            "outputList": outputs,
            "passedList": passed
        }

        await websocket.send(json.dumps(response))
        return

    if results.returncode != 0:
        outputs, passed = [results.stderr] * len(game.get_test_cycle()), [False] * len(game.get_test_cycle())
        response = {
            "type": "test-results",
            "error": True,
            "timeLimitExceeded": False,
            "outputList": outputs,
            "passedList": passed
        }

        await websocket.send(json.dumps(response))
        return

    outputs, passed, all_passed = game.parse_results(results)

    if not all_passed:
        response = {
            "type": "test-results",
            "error": False,
            "timeLimitExceeded": False,
            "outputList": outputs,
            "passedList": passed
        }

        await websocket.send(json.dumps(response))
    else:
        game.add_commit(player_id, code)
        await game.set_voting()

        response = {
            "type": "coding-over",
            "reason": "solved",
            "solvedBy": player_id,
            "commits": game.get_commits(),
            "votes": game.get_votes(),
            "chat": game.get_chat()
        }

        await room.broadcast(response)

@handler("cast-vote")
async def handle_cast_vote(websocket, data):
    try:
        room_id = data["roomId"]
    except KeyError:
        await websocket.send("Missing room ID")
        return
    try:
        player_id = data["playerId"]
    except KeyError:
        await websocket.send("Missing player ID")
        return
    try:
        voted_id = data["votedId"]
    except KeyError:
        await websocket.send("Missing voted ID")
        return

    if not room_manager.room_exists(room_id):
        await websocket.send("No room found: " + room_id)
        return

    room = room_manager.get_room(room_id)
    if not room.game_started():
        await websocket.send("Game not in progress")
        return

    game = room.get_game()

    if game.state != GameState.VOTING:
        await websocket.send("Voting not in progress")
        return

    game.cast_vote(player_id, voted_id)

    response = {
        "type": "vote-casted",
        "voteList": game.get_votes(),
        "chat": game.get_chat()
    }
    await room.broadcast(response)

    if game.get_number_of_votes() == room.get_number_of_players():
        await game.set_results()

        response = {
            "type": "voting-over",
            "voted": game.get_voted(),
            "votedCorrectly": game.get_imposter_id() in game.get_voted()
        }
        await room.broadcast(response)

async def websocket_handler(websocket):
    print("Client connected")
    connected_room_id = None
    connected_player_id = None

    try:
        async for message in websocket:
            try:
                data = json.loads(message)
            except json.JSONDecodeError:
                await websocket.send("Invalid JSON")
                continue

            try:
                msg_type = data["type"]
            except KeyError:
                await websocket.send("Missing message type")
                continue

            try:
                handler_func = handlers.get(msg_type)
            except TypeError:
                handler_func = None
            if not handler_func:
                await websocket.send(f"Unknown message type: {msg_type}")
                continue

            result = await handler_func(websocket, data)
            if result:
                if "roomId" in result:
                    connected_room_id = result["roomId"]
                if "playerId" in result:
                    connected_player_id = result["playerId"]
    except websockets.exceptions.ConnectionClosed:
        print("Client disconnected")
    finally:
        await handle_disconnect(connected_room_id, connected_player_id)

async def main():
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8765"))

    async with websockets.serve(websocket_handler, host, port):
        print(f"Running on ws://{host}:{port}")
        await asyncio.Future()

asyncio.run(main())
