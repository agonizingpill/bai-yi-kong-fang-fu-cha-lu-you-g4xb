from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class RegisterSighting(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Text
    room_code: Text
    visit_day: Text
    count: int
    photo_receipt: Text
    desk_note: Text


class RecountSighting(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Text
    photo_receipt: Text
    recount_count: int


class AdjudicateSighting(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Text
    final_count: int
