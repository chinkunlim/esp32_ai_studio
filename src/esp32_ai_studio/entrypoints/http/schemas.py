"""HTTP request and response schemas (validated at the edge, then turned into domain objects)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class GreetingIn(BaseModel):
    """Request body of `POST /greetings`.

    Attributes:
        user_name: Name to greet (1-100 characters).
    """

    user_name: str = Field(min_length=1, max_length=100)


class GreetingOut(BaseModel):
    """Response body of the greeting endpoints.

    Attributes:
        message: Greeting text.
        environment: Environment that produced it.
    """

    message: str
    environment: str
