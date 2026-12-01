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


class ModelOptionOut(BaseModel):
    """Serialized OpenAI model option with pricing metadata."""

    id: str
    label: str
    tier: str
    input_cost_per_1m: float
    output_cost_per_1m: float
    description: str
    is_default: bool


class PinMappingOut(BaseModel):
    """Serialized hardware pinout entry."""

    component: str
    board_label: str
    gpio: str
    direction: str
    key: str
    notes: str


class BoardInfoOut(BaseModel):
    """Board and model metadata returned by `GET /api/models`."""

    board_name: str
    models: list[ModelOptionOut]
    pinout: list[PinMappingOut]


class SerialPortOut(BaseModel):
    """Detected serial port item."""

    device: str
    description: str
    is_likely_esp32: bool


class GenerateIn(BaseModel):
    """Request body of `POST /api/generate`."""

    prompt: str = Field(min_length=1, max_length=4000)
    model: str = Field(default="gpt-4o-mini", min_length=1, max_length=80)
    api_key: str = Field(default="", max_length=300)
    allow_expensive: bool = False
    error_context: str = Field(default="", max_length=4000)
    current_code: str = Field(default="", max_length=20000)


class ApiKeyIn(BaseModel):
    """Request body of `POST /api/settings/api-key`."""

    api_key: str = Field(default="", max_length=300)


class ApiKeyStatusOut(BaseModel):
    """Masked API key status returned by settings endpoints."""

    configured: bool
    masked_key: str
    env_file: str


class OpenAIConnectionTestOut(BaseModel):
    """Response body of `POST /api/settings/test-openai`."""

    ok: bool
    message: str


class GenerateOut(BaseModel):
    """Response body of `POST /api/generate`."""

    code: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: float
    uses_oled: bool


class UploadIn(BaseModel):
    """Request body of `POST /api/upload`."""

    port: str = Field(min_length=1, max_length=200)
    code: str = Field(min_length=1, max_length=30000)


class UploadOut(BaseModel):
    """Response body of `POST /api/upload`."""

    success: bool
    port: str
    uploaded_files: list[str]
    log: str


class SerialReadIn(BaseModel):
    """Request body of `POST /api/serial`."""

    port: str = Field(min_length=1, max_length=200)
    duration_seconds: float = Field(default=2.0, ge=0.2, le=10.0)


class SerialReadOut(BaseModel):
    """Response body of `POST /api/serial`."""

    port: str
    output: str
    has_error: bool


class PortProbeIn(BaseModel):
    """Request body of `POST /api/ports/probe`."""

    port: str = Field(min_length=1, max_length=200)


class PortProbeOut(BaseModel):
    """Response body of `POST /api/ports/probe`."""

    connected: bool
    port: str
    firmware_info: str
    message: str


class HardwareCheckItemOut(BaseModel):
    """Single peripheral check result."""

    board_label: str
    gpio: str
    component: str
    status: str
    detail: str


class HardwareCheckOut(BaseModel):
    """Response body of `POST /api/ports/hardware-check`."""

    success: bool
    port: str
    summary: str
    items: list[HardwareCheckItemOut]


class InputSnapshotIn(BaseModel):
    """Request body of `POST /api/ports/inputs`."""

    port: str = Field(min_length=1, max_length=200)
    include_dht: bool = False


class InputSnapshotOut(BaseModel):
    """Response body of `POST /api/ports/inputs`."""

    success: bool
    port: str
    readings: dict[str, object]
    error: str = ""


class OutputTestIn(BaseModel):
    """Request body of `POST /api/ports/output-test`."""

    port: str = Field(min_length=1, max_length=200)
    target: str = Field(min_length=1, max_length=40)
    action: str = Field(default="test", max_length=20)


class OutputTestOut(BaseModel):
    """Response body of `POST /api/ports/output-test`."""

    success: bool
    port: str
    target: str
    action: str
    message: str


class SaveProgramIn(BaseModel):
    """Request body of `POST /api/programs`."""

    name: str = Field(min_length=1, max_length=120)
    code: str = Field(min_length=1, max_length=30000)
    prompt: str = Field(default="", max_length=4000)
    model: str = Field(default="", max_length=80)


class SavedProgramOut(BaseModel):
    """Serialized saved MicroPython program."""

    slug: str
    name: str
    folder_path: str
    prompt: str
    model: str
    saved_at: str
    code: str
