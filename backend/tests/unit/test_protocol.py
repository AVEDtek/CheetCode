import json

import pytest

from cheetcode import protocol as p


def parse(**fields):
    return p.parse_inbound(json.dumps(fields))


def test_parses_each_message_type():
    assert parse(type="create-room", playerId="alice") == p.CreateRoom(type="create-room", player_id="alice")
    assert parse(type="join-room", roomId="ABC123", playerId="bob").room_id == "ABC123"
    assert isinstance(parse(type="leave-room"), p.LeaveRoom)
    assert isinstance(parse(type="start-game"), p.StartGame)
    assert isinstance(parse(type="set-ready"), p.SetReady)
    assert parse(type="new-code", code="x").code == "x"
    assert isinstance(parse(type="run-test-cycle", code="x"), p.RunTests)
    assert parse(type="send-message", message="hi", timestamp="10:42 AM").timestamp == "10:42 AM"
    assert parse(type="cast-vote", votedId="bob").voted_id == "bob"


def test_identity_fields_from_the_client_are_ignored():
    msg = parse(type="cast-vote", playerId="someone-else", roomId="X", votedId="bob")
    assert not hasattr(msg, "player_id")


def test_accepts_bytes():
    assert isinstance(p.parse_inbound(b'{"type": "start-game"}'), p.StartGame)


@pytest.mark.parametrize("raw, code, message", [
    ("{nope", "invalid-json", "Invalid JSON"),
    ("[1]", "invalid-message", "Message must be a JSON object"),
    ('{"code": "x"}', "missing-type", "Missing message type"),
    ('{"type": "explode"}', "unknown-type", "Unknown message type: explode"),
    ('{"type": "join-room", "playerId": "bob"}', "invalid-message", None),
    ('{"type": "new-code", "code": 5}', "invalid-message", None),
])
def test_rejects_malformed_messages(raw, code, message):
    with pytest.raises(p.ProtocolError) as e:
        p.parse_inbound(raw)
    assert e.value.code == code
    if message:
        assert e.value.message == message


def test_missing_field_error_names_the_wire_field():
    with pytest.raises(p.ProtocolError) as e:
        parse(type="join-room", playerId="bob")
    assert "roomId" in e.value.message


@pytest.mark.parametrize("fields", [
    {"type": "new-code", "code": "x" * (p.MAX_CODE_LENGTH + 1)},
    {"type": "send-message", "message": "x" * (p.MAX_CHAT_LENGTH + 1)},
    {"type": "send-message", "message": ""},
    {"type": "send-message", "message": "hi", "timestamp": "x" * 33},
    {"type": "create-room", "playerId": "x" * (p.MAX_ID_LENGTH + 1)},
])
def test_enforces_size_limits(fields):
    with pytest.raises(p.ProtocolError) as e:
        parse(**fields)
    assert e.value.code == "invalid-message"


def test_outbound_messages_use_camel_case_and_drop_unset_optionals():
    msg = p.CodingOver(reason="timeout", commits=[p.Commit(player_id="System", code="")],
                       votes={"a": 0}, chat=[])
    assert json.loads(msg.to_json()) == {
        "type": "coding-over", "reason": "timeout",
        "commits": [{"player_id": "System", "code": ""}], "votes": {"a": 0}, "chat": [],
    }
    assert json.loads(p.CodingTimeLeft(coding_time_left=3, turn_time_left=1).to_json()) == {
        "type": "coding-time-left", "codingTimeLeft": 3, "turnTimeLeft": 1}
