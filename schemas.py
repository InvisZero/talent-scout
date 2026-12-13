"""Pydantic models that force the LLM to reply in a fixed shape."""
from typing import Literal

from pydantic import BaseModel, Field

# Countries the Adzuna API covers, plus a value for everything else.
CountryCode = Literal[
    "at", "au", "be", "br", "ca", "ch", "de", "es", "fr", "gb",
    "in", "it", "mx", "nl", "nz", "pl", "sg", "us", "za", "unsupported",
]


class RequestCheck(BaseModel):
    is_clear: bool = Field(description="True if a job search can start without asking anything")
    questions: list[str] = Field(
        default_factory=list, description="1-3 short questions if not clear, otherwise empty"
    )
    role: str = Field(description="Best-guess standard job title")
    country_code: CountryCode = Field(description="Country of the location")
    where: str = Field(
        description="ONE city or state name a job site recognises (never a region such as "
        "'North Texas'); empty string for the whole country"
    )
    state: str = Field(default="", description="State or province containing it, else empty")
    assumptions: list[str] = Field(
        default_factory=list, description="Guesses made about the request"
    )


class SearchPlan(BaseModel):
    titles: list[str] = Field(description="2-4 job title variants employers use for this role")
    max_days_old: int = Field(default=30, description="How recent postings must be, in days")


class PostingSkills(BaseModel):
    index: int = Field(description="The posting's number as given")
    relevant: bool = Field(description="False only if this is clearly a different kind of job")
    skills: list[str] = Field(default_factory=list, description="Skills named in the text")


class BatchSkills(BaseModel):
    postings: list[PostingSkills]


class BriefText(BaseModel):
    summary: str = Field(description="2-3 sentences on this market, without any numbers")
    job_title: str = Field(description="Suggested job title for the advert")
    outlook: Literal["Favourable", "Competitive", "Hard to fill"]
    outlook_reason: str = Field(description="One line, without any numbers")
