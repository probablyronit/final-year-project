"""Validated inputs shared by imports, manual prediction and API lookup."""

import re
from zoneinfo import ZoneInfo
from datetime import date, datetime, timezone
from typing import Annotated, Literal
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

LANGUAGES = dict(
    hi="Hindi",
    te="Telugu",
    ta="Tamil",
    ml="Malayalam",
    kn="Kannada",
    bn="Bengali",
    mr="Marathi",
    pa="Punjabi",
    gu="Gujarati",
    or_="Odia",
    as_="Assamese",
    ur="Urdu",
    kok="Konkani",
    bho="Bhojpuri",
    en="English",
)
LANGUAGES["or"] = LANGUAGES.pop("or_")
LANGUAGES["as"] = LANGUAGES.pop("as_")
TARGETS = {
    "lifetime_india_net": ("India", "net"),
    "opening_day_india_net": ("India", "net"),
    "opening_weekend_india_net": ("India", "net"),
    "worldwide_gross": ("worldwide", "gross"),
}
Id = Annotated[str, Field(min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9_.:-]+$")]
Text = Annotated[str, Field(min_length=1, max_length=220)]
Amount = Annotated[float, Field(ge=0, le=1000000, allow_inf_nan=False)]


class Strict(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class Identity(Strict):
    movie_id: Id
    title: Text
    original_language: str
    release_date: date

    @field_validator("original_language")
    @classmethod
    def supported(cls, value):
        if value not in LANGUAGES:
            raise ValueError("Unsupported original language code")
        return value


class Metadata(Strict):
    genres: list[Text] = Field(default_factory=list, max_length=20)
    cast: list[Text] = Field(default_factory=list, max_length=40)
    director: Text | None = None
    studio: Text | None = None
    budget: Amount | None = None
    runtime: int | None = Field(None, ge=1, le=1000)
    franchise: bool | None = None
    release_languages: list[str] = Field(default_factory=list, max_length=30)
    plot: str | None = Field(None, max_length=5000)
    competition: int | None = Field(None, ge=0, le=500)
    holiday: bool | None = None
    scale: Literal["small", "medium", "large"] | None = None
    screens: int | None = Field(None, ge=1, le=100000)
    trailer_id: str | None = Field(None, pattern=r"^[A-Za-z0-9_-]{11}$")
    trailer_published_on: date | None = None
    poster_url: HttpUrl | None = None

    @field_validator("genres", "cast", "release_languages", mode="before")
    @classmethod
    def lists(cls, v):
        if isinstance(v, str):
            return [x.strip() for x in v.split("|") if x.strip()]
        return v

    @field_validator("release_languages")
    @classmethod
    def langs(cls, v):
        if set(v) - LANGUAGES.keys():
            raise ValueError("Unknown release language")
        return list(dict.fromkeys(v))


class Evidence(Strict):
    movie_id: Id
    source_url: HttpUrl
    retrieved_at: datetime
    verification_status: Literal["verified", "demo", "unverified"]

    @field_validator("retrieved_at")
    @classmethod
    def utc(cls, v):
        if v.tzinfo is None or v > datetime.now(timezone.utc):
            raise ValueError(
                "retrieved_at requires a past or current timezone-aware timestamp"
            )
        return v.astimezone(timezone.utc)


class Snapshot(Metadata, Evidence):
    available_on: date

    @model_validator(mode="after")
    def dates(self):
        if self.available_on > self.retrieved_at.astimezone(
            ZoneInfo("Asia/Kolkata")
        ).date() or (
            self.trailer_published_on and self.trailer_published_on > self.available_on
        ):
            raise ValueError("Invalid snapshot availability")
        return self


class Collection(Evidence):
    target: str
    value: Amount
    territory: str
    basis: str
    currency: Literal["INR"]
    unit: Literal["crore"]
    scope: Literal["all_languages"]
    reported_on: date

    @model_validator(mode="after")
    def dimensions(self):
        if TARGETS.get(self.target) != (self.territory, self.basis):
            raise ValueError("Territory and basis must match the target definition")
        if (
            self.reported_on
            > self.retrieved_at.astimezone(ZoneInfo("Asia/Kolkata")).date()
        ):
            raise ValueError("Report postdates retrieval")
        return self


class CommentRow(Evidence):
    comment_id: Id
    kind: Literal["trailer", "review"]
    trailer_id: str | None = Field(None, pattern=r"^[A-Za-z0-9_-]{11}$")
    text: str = Field(min_length=1, max_length=8000)
    language: str | None = Field(None, max_length=30)
    published_at: datetime
    available_at: datetime

    @model_validator(mode="after")
    def times(self):
        if (
            any(v.tzinfo is None for v in (self.published_at, self.available_at))
            or not self.published_at <= self.available_at <= self.retrieved_at
        ):
            raise ValueError(
                "Require publication <= availability <= retrieval with timezones"
            )
        if self.kind == "trailer" and not self.trailer_id:
            raise ValueError("Trailer comments require an official trailer ID")
        return self


class Engagement(Evidence):
    trailer_id: str = Field(pattern=r"^[A-Za-z0-9_-]{11}$")
    observed_on: date
    views: int = Field(ge=0)
    likes: int | None = Field(None, ge=0)

    @model_validator(mode="after")
    def dates(self):
        if (
            self.observed_on
            > self.retrieved_at.astimezone(ZoneInfo("Asia/Kolkata")).date()
        ):
            raise ValueError("Observation postdates retrieval")
        return self


class PredictionInput(Metadata, Identity):
    movie_id: Id = "manual"
    prediction_date: date
    trailer_url: HttpUrl | None = None

    @model_validator(mode="after")
    def prerelease(self):
        if (
            self.prediction_date >= self.release_date
            or self.prediction_date > datetime.now(ZoneInfo("Asia/Kolkata")).date()
        ):
            raise ValueError(
                "Choose a prediction date before release and no later than today"
            )
        if (
            self.trailer_published_on
            and self.trailer_published_on > self.prediction_date
        ):
            raise ValueError("Trailer postdates the forecast")
        if self.trailer_url:
            from urllib.parse import parse_qs, urlparse

            parsed = urlparse(str(self.trailer_url))
            video = (
                parsed.path.strip("/")
                if parsed.hostname == "youtu.be"
                else parse_qs(parsed.query).get("v", [""])[0]
            )
            if parsed.hostname not in (
                "youtube.com",
                "www.youtube.com",
                "m.youtube.com",
                "youtu.be",
            ) or not re.fullmatch(r"[\w-]{11}", video, re.ASCII):
                raise ValueError("Provide a YouTube watch or youtu.be trailer URL")
            if self.trailer_id and self.trailer_id != video:
                raise ValueError("Trailer ID and URL disagree")
            self.trailer_id = video
        return self
