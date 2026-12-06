from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Code = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9-]{2,31}$")]
Title = Annotated[str, Field(min_length=2, max_length=140)]


class EditionSheet(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    edition_code: Code
    series_title: Title
    volume_number: Annotated[int, Field(ge=1, le=200)]
    edition_tag: Code
    rights_ref: Code
    rights_until: date
    on_hand: Annotated[int, Field(ge=0, le=200000)]
    minimum_print: Annotated[int, Field(ge=1, le=200000)]
    pack_size: Annotated[int, Field(ge=1, le=5000)]
    lead_weeks: Annotated[int, Field(ge=1, le=12)]


class OutletSheet(BaseModel):
    outlet_code: Code
    outlet_kind: Literal["bookshop", "convention", "direct"]


class OutletWeek(BaseModel):
    week_start: date
    disposition: Literal["complete", "stockout"]
    sold: Annotated[int, Field(ge=0, le=100000)]


class ForecastPacket(BaseModel):
    start_week: date
    end_week: date
    coverage_weeks: Annotated[int, Field(ge=1, le=16)]


class PrintAuthorization(BaseModel):
    purchase_code: Code
    press_day: date
    copies: Annotated[int, Field(ge=1, le=2000000)]
    rights_ref: Code
    proof_ref: Code


class WeeklyBatchSheet(PrintAuthorization):
    """周批次签批单：与原签批单同口径，另可显式指定周起始日与被提交的测算。

    ``forecast_code`` 缺省时由签批接口按仲裁规则从本周已测算卷中直接挑选
    中签卷；提供时则要求该测算正是仲裁中签卷，否则返回 409 并附决策单。
    """

    week_start: date | None = None
    forecast_code: UUID | None = None
