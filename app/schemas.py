from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


Platform = Literal["linkedin", "instagram"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Hashtag = Annotated[str, StringConstraints(pattern=r"^#[A-Za-z0-9_]+$")]


class GenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    platform: Platform
    transcript: str = Field(min_length=1, max_length=1200)


class SocialPost(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hook: Text
    body: Text
    call_to_action: Text
    hashtags: list[Hashtag] = Field(min_length=2, max_length=5)


class GenerationResponse(BaseModel):
    platform: Platform
    model: str
    post: SocialPost

