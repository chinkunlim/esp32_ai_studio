"""Domain layer: pure data models with no I/O and no framework dependencies."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GreetingRequest:
    """A request to greet one user.

    Attributes:
        user_name: Name typed by the user (may contain surrounding spaces).
    """

    user_name: str


@dataclass(frozen=True)
class GreetingResult:
    """The greeting produced by the service layer.

    Attributes:
        message: Final greeting text.
        environment: Environment the greeting was produced in.
    """

    message: str
    environment: str


@dataclass(frozen=True)
class ModelOption:
    """An allowed OpenAI model with pricing metadata and budget tier.

    Attributes:
        id: OpenAI API model identifier.
        label: Human-readable display label.
        tier: Cost tier (`budget` or `standard`).
        input_cost_per_1m: USD per 1M input tokens.
        output_cost_per_1m: USD per 1M output tokens.
        description: Short description of best use case.
        is_default: Whether this is the default selected model.
    """

    id: str
    label: str
    tier: str
    input_cost_per_1m: float
    output_cost_per_1m: float
    description: str
    is_default: bool = False


@dataclass(frozen=True)
class PinMapping:
    """Hardware pin mapping entry for CIRCUS Pi EZ Start Kit+ (ESP-32S).

    Attributes:
        component: Peripheral name in Chinese/English.
        board_label: Silkscreen label on the carrier board (e.g. `IO0`).
        gpio: ESP32 GPIO number or pair.
        direction: Pin role (`input` or `output`).
        key: Short identifier used by live input/output test APIs.
        notes: MicroPython usage notes.
    """

    component: str
    board_label: str
    gpio: str
    direction: str
    key: str
    notes: str


MODEL_CATALOG: tuple[ModelOption, ...] = (
    ModelOption(
        id="gpt-4o-mini",
        label="GPT-4o mini ($ 極省・預設)",
        tier="budget",
        input_cost_per_1m=0.15,
        output_cost_per_1m=0.60,
        description="預設推薦：極低成本、速度極快，足以應付絕大多數 MicroPython 程式撰寫。",
        is_default=True,
    ),
    ModelOption(
        id="gpt-5-nano",
        label="GPT-5 nano ($ 超省・極速)",
        tier="budget",
        input_cost_per_1m=0.05,
        output_cost_per_1m=0.40,
        description="超低單價新一代小模型，適合簡單感測器、LED、按鍵控制。",
    ),
    ModelOption(
        id="gpt-5.4-nano",
        label="GPT-5.4 nano ($ 超省・最新)",
        tier="budget",
        input_cost_per_1m=0.05,
        output_cost_per_1m=0.40,
        description="最新超省錢小模型，反應快速。",
    ),
    ModelOption(
        id="gpt-5-mini",
        label="GPT-5 mini ($ 經濟・聰明)",
        tier="budget",
        input_cost_per_1m=0.25,
        output_cost_per_1m=2.00,
        description="新一代經濟主力，邏輯與 MicroPython 程式品質極佳。",
    ),
    ModelOption(
        id="gpt-5.4-mini",
        label="GPT-5.4 mini ($ 經濟・最新主力)",
        tier="budget",
        input_cost_per_1m=0.25,
        output_cost_per_1m=2.00,
        description="最新一代經濟型主力模型，兼顧品質與預算。",
    ),
    ModelOption(
        id="gpt-4.1-mini",
        label="GPT-4.1 mini ($ 經濟・穩定)",
        tier="budget",
        input_cost_per_1m=0.40,
        output_cost_per_1m=1.60,
        description="程式撰寫與除錯能力穩定，價格依然親民。",
    ),
    ModelOption(
        id="gpt-5",
        label="GPT-5 ($$ 進階・旗艦)",
        tier="standard",
        input_cost_per_1m=1.25,
        output_cost_per_1m=10.00,
        description="旗艦模型，適合複雜多感測器整合（需關閉省錢保護）。",
    ),
    ModelOption(
        id="gpt-5.4",
        label="GPT-5.4 ($$ 進階・最新旗艦)",
        tier="standard",
        input_cost_per_1m=2.00,
        output_cost_per_1m=12.00,
        description="最新旗艦模型（需關閉省錢保護）。",
    ),
    ModelOption(
        id="gpt-4.1",
        label="GPT-4.1 ($$ 進階・程式專用)",
        tier="standard",
        input_cost_per_1m=2.00,
        output_cost_per_1m=8.00,
        description="高階程式模型（需關閉省錢保護）。",
    ),
    ModelOption(
        id="gpt-4o",
        label="GPT-4o ($$ 進階・通用)",
        tier="standard",
        input_cost_per_1m=2.50,
        output_cost_per_1m=10.00,
        description="通用進階模型（需關閉省錢保護）。",
    ),
    ModelOption(
        id="o3",
        label="o3 ($$ 推理・複雜除錯)",
        tier="standard",
        input_cost_per_1m=2.00,
        output_cost_per_1m=8.00,
        description="深度推理模型，適合排查困難 bug（需關閉省錢保護）。",
    ),
)

EZ_START_KIT_PINOUT: tuple[PinMapping, ...] = (
    PinMapping(
        "光感測器 (Light Sensor)", "IO1", "GPIO39", "input", "light", "ADC1_CH3（僅輸入，需設 ATTN_11DB）"
    ),
    PinMapping(
        "可變電阻 (Potentiometer)", "IO2", "GPIO34", "input", "pot", "ADC1_CH6（僅輸入，需設 ATTN_11DB）"
    ),
    PinMapping("按鍵 A (Button A)", "IO11", "GPIO5", "input", "btn_a", "數位輸入（通常為上拉，按下為 0）"),
    PinMapping("按鍵 B (Button B)", "IO15", "GPIO36", "input", "btn_b", "僅輸入，無內部上拉電阻"),
    PinMapping("紅外線接收 (IR Receiver)", "IO3", "GPIO33", "input", "ir", "數位輸入"),
    PinMapping("溫濕度感測器 (DHT11)", "IO7", "GPIO15", "input", "dht11", "dht.DHT11(Pin(15))"),
    PinMapping("蜂鳴器 (Buzzer)", "IO0", "GPIO14", "output", "buzzer", "PWM 輸出音調"),
    PinMapping("紅燈 (Red LED)", "IO4", "GPIO16", "output", "led_r", "數位輸出 / PWM"),
    PinMapping("黃燈 (Yellow LED)", "IO5", "GPIO12", "output", "led_y", "數位輸出 / PWM"),
    PinMapping("綠燈 (Green LED)", "IO6", "GPIO13", "output", "led_g", "數位輸出 / PWM"),
    PinMapping("繼電器 (Relay)", "IO13", "GPIO25", "output", "relay", "數位輸出"),
    PinMapping("RGB LED (NeoPixel x3)", "IO16", "GPIO26", "output", "rgb", "neopixel.NeoPixel(Pin(26), 3)"),
    PinMapping(
        "OLED 顯示器 (I2C SSD1306)",
        "IO17 / IO18",
        "SCL: GPIO22, SDA: GPIO21",
        "output",
        "oled",
        "SoftI2C + ssd1306",
    ),
)


@dataclass(frozen=True)
class ApiKeyStatus:
    """Masked API key status returned to the settings UI (never exposes the raw secret).

    Attributes:
        configured: Whether an OpenAI API key is currently set.
        masked_key: Masked preview string (e.g. `sk-••••1234`).
        env_file: Basename of the `.env` file storing the key.
    """

    configured: bool
    masked_key: str
    env_file: str


@dataclass(frozen=True)
class GenerateCodeRequest:
    """Request to generate or fix MicroPython code using OpenAI.

    Attributes:
        prompt: User's natural-language feature description.
        model: Requested OpenAI model ID.
        api_key: Optional OpenAI API key (falls back to `.env` if empty).
        allow_expensive: Whether standard-tier (pricier) models are permitted.
        error_context: Optional serial traceback/error when asking AI to fix code.
        current_code: Optional existing code when asking AI to fix or modify.
    """

    prompt: str
    model: str
    api_key: str = ""
    allow_expensive: bool = False
    error_context: str = ""
    current_code: str = ""


@dataclass(frozen=True)
class GenerateCodeResult:
    """Generated MicroPython code and usage/cost accounting.

    Attributes:
        code: Clean MicroPython source code ready for `main.py`.
        model: Model ID that actually ran.
        prompt_tokens: Input token count.
        completion_tokens: Output token count.
        estimated_cost_usd: Estimated API cost in USD.
        uses_oled: Whether the code imports `ssd1306`.
    """

    code: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: float
    uses_oled: bool


@dataclass(frozen=True)
class SerialPortInfo:
    """Detected serial port on the host machine.

    Attributes:
        device: Device path, e.g. `/dev/cu.usbserial-0001`.
        description: Human-readable port description.
        is_likely_esp32: Heuristic flag for USB-UART bridges (CP210x/CH340/USB).
    """

    device: str
    description: str
    is_likely_esp32: bool


@dataclass(frozen=True)
class UploadRequest:
    """Request to upload MicroPython code to an ESP32 over serial.

    Attributes:
        port: Serial device path.
        code: MicroPython source code to write as `main.py`.
    """

    port: str
    code: str


@dataclass(frozen=True)
class UploadResult:
    """Result of uploading code to ESP32 and resetting it.

    Attributes:
        success: Whether `mpremote` upload succeeded.
        port: Target serial port.
        uploaded_files: Files written to ESP32 (e.g. `['main.py', 'ssd1306.py']`).
        log: Upload and boot output log.
    """

    success: bool
    port: str
    uploaded_files: tuple[str, ...]
    log: str


@dataclass(frozen=True)
class SerialReadResult:
    """Snapshot of serial output from the ESP32.

    Attributes:
        port: Target serial port.
        output: Captured serial text.
        has_error: Whether a Python Traceback/Error was detected.
    """

    port: str
    output: str
    has_error: bool


@dataclass(frozen=True)
class Esp32ProbeResult:
    """Result of probing a serial port for a responsive MicroPython ESP32.

    Attributes:
        connected: Whether MicroPython responded on the port.
        port: Target serial port.
        firmware_info: Reported MicroPython platform/version string if connected.
        message: Human-readable connection status message.
    """

    connected: bool
    port: str
    firmware_info: str
    message: str


@dataclass(frozen=True)
class HardwareCheckItem:
    """Single peripheral GPIO verification result on EZ Start Kit+.

    Attributes:
        board_label: Carrier board label (e.g. `IO7`, `IO17/IO18`).
        gpio: Tested ESP32 GPIO(s).
        component: Peripheral name.
        status: `ok`, `warn`, or `error`.
        detail: Measured value or diagnostic message.
    """

    board_label: str
    gpio: str
    component: str
    status: str
    detail: str


@dataclass(frozen=True)
class HardwareCheckResult:
    """Full EZ Start Kit+ hardware & GPIO compatibility check result.

    Attributes:
        success: Whether the check ran and core peripherals matched.
        port: Target serial port.
        summary: Overall summary message.
        items: Per-peripheral check items.
    """

    success: bool
    port: str
    summary: str
    items: tuple[HardwareCheckItem, ...]


@dataclass(frozen=True)
class InputSnapshotResult:
    """Live snapshot of all EZ Start Kit+ input pins.

    Attributes:
        success: Whether reading succeeded.
        port: Target serial port.
        readings: Mapping of input key (`pot`, `light`, `btn_a`, `btn_b`, `ir`, `dht11`) to values.
        error: Error message if reading failed.
    """

    success: bool
    port: str
    readings: dict[str, object]
    error: str = ""


@dataclass(frozen=True)
class OutputTestResult:
    """Result of triggering an output peripheral test on EZ Start Kit+.

    Attributes:
        success: Whether the command executed cleanly on ESP32.
        port: Target serial port.
        target: Output key (`led_r`, `led_y`, `led_g`, `relay`, `buzzer`, `rgb`, `oled`, `all_off`).
        action: Requested action (`on`, `off`, `test`).
        message: Human-readable confirmation message.
    """

    success: bool
    port: str
    target: str
    action: str
    message: str


@dataclass(frozen=True)
class SavedProgramInfo:
    """Metadata and source code for a user-saved MicroPython program.

    Attributes:
        slug: Folder/file identifier (safe ASCII/alphanumeric slug).
        name: Human-readable program title.
        folder_path: Absolute path to the saved folder inside `DATA_DIR/output/saved_programs`.
        prompt: Original prompt or note associated with the program.
        model: Model ID that generated it (or `manual`).
        saved_at: ISO timestamp when saved.
        code: MicroPython source code (`main.py`).
    """

    slug: str
    name: str
    folder_path: str
    prompt: str
    model: str
    saved_at: str
    code: str


@dataclass(frozen=True)
class SaveProgramRequest:
    """Request to save a MicroPython program into its own folder.

    Attributes:
        name: Human-readable program title.
        code: MicroPython source code (`main.py`).
        prompt: Feature prompt or note.
        model: Model ID used to generate the code.
    """

    name: str
    code: str
    prompt: str = ""
    model: str = ""
