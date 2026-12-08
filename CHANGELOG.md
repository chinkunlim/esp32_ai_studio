# Changelog

All notable changes to **esp32_ai_studio** are documented here
(format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions: [SemVer](https://semver.org/)).

## [Unreleased]

### Added
- ESP32 MicroPython AI Web Studio tailored to CIRCUS Pi EZ Start Kit+ (ESP-32S) with 13-pin hardware mapping.
- OpenAI model selector with Budget Guard (`gpt-4o-mini` default, blocking `-pro` models), `.env` API key settings modal, and zero-cost `/v1/models` connection test.
- USB auto-detection/connection, 13-item GPIO & I2C OLED (`0x3c`) hardware match check, live Input monitor with 375ms button latch, and interactive Output testing.
- Iterative code refinement, serial error auto-fix, Google-style docstring enforcement, saved-programs folder management (`DATA_DIR/output/saved_programs/`), 9 example prompts, MCP tools, and `install.sh`.

### Fixed
- Added `Pin.PULL_UP` on Button A (`GPIO5`) and 25x15ms latch sampling so short button presses are reliably detected.
- Added `reasoning_effort="low"` and `max_completion_tokens=6000` for `gpt-5*` / `o3` models to prevent reasoning tokens from exhausting output budget.

### Documentation
- docs(adr/issues): update adr/issues documentation (ADR-001, ISSUE-001) (by `@Antigravity`)

## [0.1.0] - 2026-12-01
### Added
- Initial project scaffold (framework v3.6.0).
