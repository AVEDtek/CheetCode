import json
import random

import pytest
from pydantic import ValidationError

from cheetcode.config import Settings
from cheetcode.problems import Problem, ProblemBank
from support.factories import ADD


def test_bundled_problem_bank_loads_and_derives_entrypoints():
    bank = ProblemBank.load(Settings().problems_path)
    assert [p.entrypoint for p in bank.problems] == ["twoSum", "lengthOfLongestSubstring", "minWindow"]
    assert all(p.tests for p in bank.problems)


def test_pick_uses_the_given_rng():
    bank = ProblemBank.load(Settings().problems_path)
    assert bank.pick(random.Random(1)) == bank.pick(random.Random(1))


def test_problem_without_a_function_is_rejected():
    data = json.loads(ADD.model_dump_json(by_alias=True))
    data.update(code="x = 1", entrypoint="")
    with pytest.raises(ValidationError, match="defines no function"):
        Problem.model_validate(data)


def test_problem_without_tests_is_rejected():
    data = json.loads(ADD.model_dump_json(by_alias=True))
    data.update(testCycle=[], entrypoint="")
    with pytest.raises(ValidationError):
        Problem.model_validate(data)


def test_settings_from_env():
    settings = Settings.from_env({
        "HOST": "127.0.0.1", "PORT": "9000", "CHEETCODE_TURN_SECONDS": "5",
        "CHEETCODE_ALLOWED_ORIGINS": "https://a.example, https://b.example",
    })
    assert (settings.host, settings.port, settings.turn_seconds) == ("127.0.0.1", 9000, 5)
    assert settings.allowed_origins == ("https://a.example", "https://b.example")
    assert settings.coding_seconds == 300


def test_settings_defaults_allow_any_origin():
    assert Settings.from_env({}).allowed_origins is None
