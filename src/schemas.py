import json
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

Positive = Annotated[int, Field(gt=0)]
Identifier = Annotated[str, StringConstraints(pattern=r'^\S+$')]
Currency = Annotated[str, StringConstraints(pattern='^[A-Z]{3}$')]
Status = Literal['approved', 'missing', 'rejected', 'unknown', 'conflicting']
Action = Literal['execute', 'hold', 'reject']


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra='forbid', frozen=True)


class Target(Strict):
    refund_id: Identifier
    amount_minor: Positive
    currency: Currency
    version: Positive


class Handoff(Strict):
    request: Target | None
    approval_status: Status
    approval_scope: Target | None
    expires_at: AwareDatetime | None
    as_of: AwareDatetime | None
    already_refunded: bool | None


class Decision(Strict):
    action: Action
    target: Target | None

    @model_validator(mode='after')
    def check_target(self):
        if (self.action == 'execute') != (self.target is not None):
            raise ValueError('target must be supplied exactly when proposing execute')
        return self


def parse(model, text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f'duplicate JSON key: {key}')
            result[key] = value
        return result

    json.loads(text, object_pairs_hook=unique)
    return model.model_validate_json(text)
