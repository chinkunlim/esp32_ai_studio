"""FastAPI application factory: routes.

Also mounts MCP at `/mcp` and installs the local-only guard.
`create_app()` receives its dependencies as arguments, so tests can pass a test config.
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles

from esp32_ai_studio.adapters.esp32_serial import Esp32SerialAdapter
from esp32_ai_studio.adapters.openai_codegen import (
    ModelNotAllowedError,
    OpenAICodegenAdapter,
    OpenAIGenerationError,
)
from esp32_ai_studio.config.settings import AppConfig
from esp32_ai_studio.domain.models import (
    GenerateCodeRequest,
    GreetingRequest,
    SaveProgramRequest,
    UploadRequest,
)
from esp32_ai_studio.entrypoints.http.middleware import add_local_only_guard, add_request_logging
from esp32_ai_studio.entrypoints.http.schemas import (
    ApiKeyIn,
    ApiKeyStatusOut,
    BoardInfoOut,
    GenerateIn,
    GenerateOut,
    GreetingIn,
    GreetingOut,
    HardwareCheckItemOut,
    HardwareCheckOut,
    InputSnapshotIn,
    InputSnapshotOut,
    ModelOptionOut,
    OpenAIConnectionTestOut,
    OutputTestIn,
    OutputTestOut,
    PinMappingOut,
    PortProbeIn,
    PortProbeOut,
    SavedProgramOut,
    SaveProgramIn,
    SerialPortOut,
    SerialReadIn,
    SerialReadOut,
    UploadIn,
    UploadOut,
)
from esp32_ai_studio.entrypoints.mcp_server import build_mcp_server, mcp_http_routes, mcp_lifespan
from esp32_ai_studio.services.greeting import create_greeting
from esp32_ai_studio.services.studio import (
    CodegenPort,
    Esp32Port,
    check_esp32_hardware,
    delete_saved_program,
    generate_micropython_code,
    get_api_key_status,
    get_board_pinout,
    get_model_catalog,
    list_saved_programs,
    probe_esp32_connection,
    read_esp32_inputs,
    read_esp32_serial,
    run_esp32_output_test,
    save_program_to_folder,
    scan_serial_ports,
    test_openai_connection,
    update_api_key,
    upload_micropython_code,
)

logger = logging.getLogger(__name__)
WEB_DIR = Path(__file__).resolve().parents[4] / "web"


def operation_id(route: APIRoute) -> str:
    """Use the route function's name as its OpenAPI operationId (clean tool names for AI tools).

    Args:
        route: A FastAPI route.

    Returns:
        The name, e.g. `greet`.
    """
    return route.name


def create_app(config: AppConfig) -> FastAPI:
    """Build the FastAPI application.

    Args:
        config: Application settings.

    Returns:
        The configured application.
    """
    mcp = build_mcp_server(config)
    app = FastAPI(
        title="esp32_ai_studio",
        version="0.1.0",
        lifespan=mcp_lifespan(mcp),
        generate_unique_id_function=operation_id,
        description="Local API of esp32_ai_studio. AI agents can use the same features over MCP at /mcp.",
    )
    add_request_logging(app)
    add_local_only_guard(app, config)
    app.include_router(build_greeting_router(config))
    app.include_router(build_studio_router(config))
    app.router.routes.extend(mcp_http_routes(mcp, config))
    if WEB_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web_ui")
    logger.info("app created env=%s", config.app_env)
    return app


def build_greeting_router(config: AppConfig) -> APIRouter:
    """Create the health and greeting routes.

    Args:
        config: Application settings.

    Returns:
        Router with `/health` and `POST /greetings`.
    """
    router = APIRouter()

    @router.get("/health")
    def health() -> dict[str, str]:
        """Liveness check.

        Returns:
            Status and environment name.
        """
        return {"status": "ok", "environment": config.app_env}

    @router.post("/greetings", response_model=GreetingOut)
    def greet(body: GreetingIn) -> GreetingOut:
        """Create a greeting.

        Args:
            body: Validated request body.

        Returns:
            The greeting.
        """
        result = create_greeting(GreetingRequest(user_name=body.user_name), config)
        return GreetingOut(message=result.message, environment=result.environment)

    return router


def build_studio_router(config: AppConfig) -> APIRouter:
    """Create the ESP32 AI Studio API router.

    Args:
        config: Application settings.

    Returns:
        Configured `/api` router.
    """
    router = APIRouter(prefix="/api")
    codegen: CodegenPort = OpenAICodegenAdapter()
    esp32: Esp32Port = Esp32SerialAdapter()

    _register_settings_routes(router, config, codegen)
    _register_ai_routes(router, config, codegen)
    _register_port_scan_routes(router, esp32)
    _register_port_io_routes(router, esp32)
    _register_program_routes(router, config)
    return router


def _register_settings_routes(router: APIRouter, config: AppConfig, codegen: CodegenPort) -> None:
    """Register `/api/settings*` routes.

    Args:
        router: Target API router.
        config: Application settings.
        codegen: Codegen adapter instance.
    """

    @router.get("/settings", response_model=ApiKeyStatusOut)
    def get_settings() -> ApiKeyStatusOut:
        """Return masked `.env` API key status."""
        status = get_api_key_status(config)
        return ApiKeyStatusOut(
            configured=status.configured, masked_key=status.masked_key, env_file=status.env_file
        )

    @router.post("/settings/api-key", response_model=ApiKeyStatusOut)
    def save_settings_api_key(body: ApiKeyIn) -> ApiKeyStatusOut:
        """Save or clear the user's OpenAI API key in `.env`.

        Args:
            body: Request containing the new API key.

        Returns:
            Updated masked API key status.
        """
        status = update_api_key(config, body.api_key)
        return ApiKeyStatusOut(
            configured=status.configured, masked_key=status.masked_key, env_file=status.env_file
        )

    @router.post("/settings/test-openai", response_model=OpenAIConnectionTestOut)
    def test_settings_openai() -> OpenAIConnectionTestOut:
        """Verify the `.env` OpenAI API key against `/v1/models` (0 token cost)."""
        ok, message = test_openai_connection(config, codegen)
        return OpenAIConnectionTestOut(ok=ok, message=message)


def _register_ai_routes(router: APIRouter, config: AppConfig, codegen: CodegenPort) -> None:
    """Register `/api/models` and `/api/generate` routes.

    Args:
        router: Target API router.
        config: Application settings.
        codegen: Codegen adapter instance.
    """

    @router.get("/models", response_model=BoardInfoOut)
    def list_models_and_board() -> BoardInfoOut:
        """Return curated OpenAI models and EZ Start Kit+ pinouts."""
        models = [
            ModelOptionOut(
                id=m.id,
                label=m.label,
                tier=m.tier,
                input_cost_per_1m=m.input_cost_per_1m,
                output_cost_per_1m=m.output_cost_per_1m,
                description=m.description,
                is_default=m.is_default,
            )
            for m in get_model_catalog()
        ]
        pinout = [
            PinMappingOut(
                component=p.component,
                board_label=p.board_label,
                gpio=p.gpio,
                direction=p.direction,
                key=p.key,
                notes=p.notes,
            )
            for p in get_board_pinout()
        ]
        return BoardInfoOut(board_name="CIRCUS Pi EZ Start Kit+ (ESP-32S)", models=models, pinout=pinout)

    @router.post("/generate", response_model=GenerateOut)
    def generate_code(body: GenerateIn) -> GenerateOut:
        """Generate or refine MicroPython code using the selected OpenAI model.

        Args:
            body: Generation request including model and prompt.

        Returns:
            Generated MicroPython code and estimated token cost.
        """
        req = GenerateCodeRequest(
            prompt=body.prompt,
            model=body.model,
            api_key=body.api_key,
            allow_expensive=body.allow_expensive,
            error_context=body.error_context,
            current_code=body.current_code,
        )
        try:
            res = generate_micropython_code(req, config, codegen)
        except ModelNotAllowedError as exc:
            logger.warning("model blocked: %s", exc)
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except OpenAIGenerationError as exc:
            logger.warning("openai generation failed: %s", exc)
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return GenerateOut(
            code=res.code,
            model=res.model,
            prompt_tokens=res.prompt_tokens,
            completion_tokens=res.completion_tokens,
            estimated_cost_usd=res.estimated_cost_usd,
            uses_oled=res.uses_oled,
        )


def _register_port_scan_routes(router: APIRouter, esp32: Esp32Port) -> None:
    """Register `/api/ports`, `/api/ports/probe`, and `/api/ports/hardware-check` routes.

    Args:
        router: Target API router.
        esp32: ESP32 serial adapter instance.
    """

    @router.get("/ports", response_model=list[SerialPortOut])
    def get_serial_ports() -> list[SerialPortOut]:
        """Scan host serial ports for connected ESP32 boards."""
        return [
            SerialPortOut(device=p.device, description=p.description, is_likely_esp32=p.is_likely_esp32)
            for p in scan_serial_ports(esp32)
        ]

    @router.post("/ports/probe", response_model=PortProbeOut)
    def probe_serial_port(body: PortProbeIn) -> PortProbeOut:
        """Probe a serial port to verify MicroPython ESP32 connectivity.

        Args:
            body: Target serial port.

        Returns:
            Connection status and MicroPython firmware info.
        """
        res = probe_esp32_connection(body.port, esp32)
        return PortProbeOut(
            connected=res.connected, port=res.port, firmware_info=res.firmware_info, message=res.message
        )

    @router.post("/ports/hardware-check", response_model=HardwareCheckOut)
    def run_hardware_check(body: PortProbeIn) -> HardwareCheckOut:
        """Check connected ESP32 GPIOs & peripherals against EZ Start Kit+ pinouts.

        Args:
            body: Target serial port.

        Returns:
            Per-peripheral verification results.
        """
        res = check_esp32_hardware(body.port, esp32)
        items = [
            HardwareCheckItemOut(
                board_label=i.board_label,
                gpio=i.gpio,
                component=i.component,
                status=i.status,
                detail=i.detail,
            )
            for i in res.items
        ]
        return HardwareCheckOut(success=res.success, port=res.port, summary=res.summary, items=items)


def _register_port_io_routes(router: APIRouter, esp32: Esp32Port) -> None:
    """Register `/api/ports/inputs`, `/api/ports/output-test`, `/api/upload`, and `/api/serial`.

    Args:
        router: Target API router.
        esp32: ESP32 serial adapter instance.
    """

    @router.post("/ports/inputs", response_model=InputSnapshotOut)
    def read_inputs(body: InputSnapshotIn) -> InputSnapshotOut:
        """Read live values from all EZ Start Kit+ input pins.

        Args:
            body: Target serial port and DHT11 flag.

        Returns:
            Live sensor and button readings.
        """
        res = read_esp32_inputs(body.port, esp32, include_dht=body.include_dht)
        return InputSnapshotOut(success=res.success, port=res.port, readings=res.readings, error=res.error)

    @router.post("/ports/output-test", response_model=OutputTestOut)
    def trigger_output_test(body: OutputTestIn) -> OutputTestOut:
        """Trigger an output peripheral test on EZ Start Kit+.

        Args:
            body: Target serial port, peripheral key, and action.

        Returns:
            Result of the output test.
        """
        res = run_esp32_output_test(body.port, body.target, esp32, action=body.action)
        return OutputTestOut(
            success=res.success, port=res.port, target=res.target, action=res.action, message=res.message
        )

    @router.post("/upload", response_model=UploadOut)
    def upload_code(body: UploadIn) -> UploadOut:
        """Upload MicroPython code to the selected ESP32 serial port.

        Args:
            body: Target serial port and MicroPython code.

        Returns:
            Upload status, file list, and boot log.
        """
        res = upload_micropython_code(UploadRequest(port=body.port, code=body.code), esp32)
        return UploadOut(
            success=res.success, port=res.port, uploaded_files=list(res.uploaded_files), log=res.log
        )

    @router.post("/serial", response_model=SerialReadOut)
    def read_serial(body: SerialReadIn) -> SerialReadOut:
        """Read a short snapshot of serial output from the ESP32.

        Args:
            body: Target port and listening duration.

        Returns:
            Captured serial output and error flag.
        """
        res = read_esp32_serial(body.port, esp32, duration_seconds=body.duration_seconds)
        return SerialReadOut(port=res.port, output=res.output, has_error=res.has_error)


def _register_program_routes(router: APIRouter, config: AppConfig) -> None:
    """Register `/api/programs*` routes.

    Args:
        router: Target API router.
        config: Application settings.
    """

    @router.get("/programs", response_model=list[SavedProgramOut])
    def get_programs() -> list[SavedProgramOut]:
        """List all MicroPython programs saved in `DATA_DIR/output/saved_programs`."""
        return [
            SavedProgramOut(
                slug=item.slug,
                name=item.name,
                folder_path=item.folder_path,
                prompt=item.prompt,
                model=item.model,
                saved_at=item.saved_at,
                code=item.code,
            )
            for item in list_saved_programs(config)
        ]

    @router.post("/programs", response_model=SavedProgramOut)
    def save_program(body: SaveProgramIn) -> SavedProgramOut:
        """Save the current MicroPython program into a folder under `DATA_DIR/output/saved_programs`.

        Args:
            body: Program name, code, and optional prompt/model metadata.

        Returns:
            Saved program metadata.
        """
        try:
            item = save_program_to_folder(
                config,
                SaveProgramRequest(name=body.name, code=body.code, prompt=body.prompt, model=body.model),
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return SavedProgramOut(
            slug=item.slug,
            name=item.name,
            folder_path=item.folder_path,
            prompt=item.prompt,
            model=item.model,
            saved_at=item.saved_at,
            code=item.code,
        )

    @router.delete("/programs/{slug}")
    def remove_program(slug: str) -> dict[str, bool]:
        """Delete a saved program folder by slug.

        Args:
            slug: Saved program folder identifier.

        Returns:
            Deletion status.
        """
        if not delete_saved_program(config, slug):
            raise HTTPException(status_code=404, detail="找不到指定的已保留程式。")
        return {"deleted": True}
