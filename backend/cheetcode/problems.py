import ast
import json
import random
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TestCase(BaseModel):
    __test__ = False  # not a pytest test class

    model_config = ConfigDict(frozen=True)

    input: dict[str, Any]
    expected: Any


class Problem(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True)

    id: int
    title: str
    difficulty: str
    description: str
    examples: list[str]
    constraints: list[str]
    topics: list[str]
    code: str  # starter code shown in the editor
    tests: list[TestCase] = Field(alias="testCycle", min_length=1)
    # The function the runner calls: the first `def` in the starter code.
    entrypoint: str = ""

    @model_validator(mode="after")
    def _derive_entrypoint(self) -> "Problem":
        if not self.entrypoint:
            name = next(
                (n.name for n in ast.walk(ast.parse(self.code)) if isinstance(n, ast.FunctionDef)),
                None,
            )
            if name is None:
                raise ValueError(f"problem {self.id}: starter code defines no function")
            object.__setattr__(self, "entrypoint", name)
        return self


class ProblemBank:
    def __init__(self, problems: list[Problem]):
        if not problems:
            raise ValueError("problem bank is empty")
        self.problems = problems

    @classmethod
    def load(cls, path: Path) -> "ProblemBank":
        data = json.loads(path.read_text())
        return cls([Problem.model_validate(p) for p in data["problems"]])

    def pick(self, rng: random.Random) -> Problem:
        return rng.choice(self.problems)
