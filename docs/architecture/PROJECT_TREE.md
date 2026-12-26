# 專案完整檔案與資料夾結構樹 (PROJECT_TREE)

> ⚠️ 本檔案由 `python3 scripts/agentctl.py tree` 自動產生，請勿手動編輯。

```text
esp32_ai_studio/
├── .agents/                                # 【AI Agent 框架層】專案設定、共用函式庫、Skills、任務卡與交接紀錄
│   ├── bin/                                # [框架腳本] commit、任務、收尾、doctor、update…（由 agentctl 呼叫）
│   │   ├── agent_task.py
│   │   ├── agentctl.py
│   │   ├── audit_project_integrity.py
│   │   ├── audit_trail.py
│   │   ├── auto_commit.py
│   │   ├── build_graph.py
│   │   ├── check_commit_msg.py
│   │   ├── check_runner.py
│   │   ├── check_staged.py
│   │   ├── ci_status.py
│   │   ├── conversations.py
│   │   ├── coverage_gate.py
│   │   ├── docs_check.py
│   │   ├── docs_lint.py
│   │   ├── docs_tool.py
│   │   ├── doctor.py
│   │   ├── feature_inventory.py
│   │   ├── finish.py
│   │   ├── framework_cmd.py
│   │   ├── guard_bash.py
│   │   ├── handover.py
│   │   ├── module_map.py
│   │   ├── parallel_tests.py
│   │   ├── push_scan.py
│   │   ├── readme_facts.py
│   │   ├── records_cmd.py
│   │   ├── redaction_cmd.py
│   │   ├── release_tag.py
│   │   ├── resource_new.py
│   │   ├── roles_cmd.py
│   │   ├── runs_cmd.py
│   │   ├── scale_cmd.py
│   │   ├── scan_compliance.py
│   │   ├── secrets_cmd.py
│   │   ├── security_check.py
│   │   ├── setup_env.py
│   │   ├── skill_cmd.py
│   │   ├── spec_trace.py
│   │   ├── state_cmd.py
│   │   ├── state_flow.py
│   │   ├── sync_agent_adapters.py
│   │   ├── test_cmd.py
│   │   ├── update_framework.py
│   │   └── update_tree.py
│   ├── handoff/                            # [交接紀錄] 頂部即時狀態看板 + 歷史交接時間軸，開工前必讀
│   │   └── LATEST.md                       # [即時交接看板] 目前分支、進行中/待接手任務、已完成與待辦事項
│   ├── hooks/                              # [版本控管的 git hooks] 由 core.hooksPath 啟用（pre-commit、pre-push）
│   │   ├── _framework.sh
│   │   ├── commit-msg
│   │   ├── graphify-refresh.sh
│   │   ├── post-checkout
│   │   ├── post-commit
│   │   ├── post-merge
│   │   ├── pre-commit
│   │   └── pre-push
│   ├── lib/                                # 框架共用 Python 函式庫 (設定載入、目錄樹註解)
│   │   ├── injection_corpus/
│   │   │   ├── code_samples.json
│   │   │   ├── credential_read.json
│   │   │   ├── direct_override.json
│   │   │   ├── exfiltration.json
│   │   │   ├── hidden_text.json
│   │   │   ├── html_injection.json
│   │   │   ├── impersonation.json
│   │   │   ├── multilingual.json
│   │   │   ├── path_traversal.json
│   │   │   ├── shell_sql.json
│   │   │   └── tool_call.json
│   │   ├── scale_templates/
│   │   │   ├── GLOSSARY.md
│   │   │   ├── ROADMAP.md
│   │   │   ├── SECURITY.md
│   │   │   └── update.sh
│   │   ├── action_pins.py
│   │   ├── adr_links.py
│   │   ├── agent_env.py
│   │   ├── agent_identity.py
│   │   ├── agent_permissions.py
│   │   ├── agents_md.py
│   │   ├── bash_guard.py
│   │   ├── changelog_fragments.py
│   │   ├── collab.py
│   │   ├── debt.py
│   │   ├── dod.py
│   │   ├── framework_install.py
│   │   ├── fw_log.py
│   │   ├── fw_run.py
│   │   ├── gitleaks-base.toml
│   │   ├── gitrun.py
│   │   ├── guard_paths.py
│   │   ├── habits.py
│   │   ├── injection_corpus.py
│   │   ├── log_redaction.py
│   │   ├── messages.py
│   │   ├── netcheck.py
│   │   ├── optional_tests.py
│   │   ├── path_rules.py
│   │   ├── peers.py
│   │   ├── project_config.py
│   │   ├── record_gate.py
│   │   ├── records_audit.py
│   │   ├── records_io.py
│   │   ├── redaction.py
│   │   ├── release_tools.py
│   │   ├── review_roles.py
│   │   ├── roadmap.py
│   │   ├── rule_registry.py
│   │   ├── scale.py
│   │   ├── secret_env.py
│   │   ├── secret_rules.py
│   │   ├── skill_support.py
│   │   ├── test_select.py
│   │   ├── toml_mini.py
│   │   ├── transcripts.py
│   │   ├── tree_annotations.py
│   │   ├── versioning.py
│   │   └── work_scope.py
│   ├── retired/
│   │   └── AGENTS.v3.6.0.md
│   ├── skills/                             # 按任務觸發的模組化 Agent Skills (SKILL.md + scripts/*.py)
│   │   ├── adr-issue-tracker/              # [Skill] ADR 與 Known Issues 自動編號與索引
│   │   │   ├── scripts/
│   │   │   │   └── tracker_cli.py
│   │   │   └── SKILL.md
│   │   ├── api-adapter-scaffold/           # [Skill] 外部 API 防腐層產生器
│   │   │   ├── scripts/
│   │   │   │   ├── browser_templates.py
│   │   │   │   └── scaffold_adapter.py
│   │   │   └── SKILL.md
│   │   ├── code-review-guard/              # [Skill] 註解、分層、秘密與函式大小靜態審查
│   │   │   ├── references/
│   │   │   │   └── checks_and_fixes.md
│   │   │   ├── scripts/
│   │   │   │   ├── guard_design.py
│   │   │   │   ├── guard_injection.py
│   │   │   │   ├── guard_project.py
│   │   │   │   ├── guard_rules.py
│   │   │   │   ├── guard_security.py
│   │   │   │   ├── guard_structure.py
│   │   │   │   ├── guard_web.py
│   │   │   │   └── review_guard.py
│   │   │   └── SKILL.md
│   │   ├── multi-role-plan/
│   │   │   ├── assets/
│   │   │   │   └── _PLAN_TEMPLATE.md
│   │   │   ├── scripts/
│   │   │   │   └── new_plan.py
│   │   │   └── SKILL.md
│   │   ├── session-closeout/               # [Skill] 收尾：測試、對話紀錄（逐字稿＋摘要）、交接、Commit
│   │   │   ├── references/
│   │   │   │   ├── closeout_steps.md
│   │   │   │   ├── docs_checklist.md
│   │   │   │   └── habits.md
│   │   │   ├── scripts/
│   │   │   │   └── closeout_runner.py
│   │   │   └── SKILL.md
│   │   ├── tdd-bugfix/                     # [Skill] 測試驅動開發與離線 Fixture 產生
│   │   │   ├── scripts/
│   │   │   │   └── tdd_runner.py
│   │   │   └── SKILL.md
│   │   └── catalog.json                    # [Skills 目錄] 各 skill 的分層 (core/stack/optional)、觸發時機與指令
│   ├── tasks/                              # [任務卡] 建立、接手、交接、完成 (agentctl task)
│   ├── framework.lock                      # [框架鎖定檔] 框架版本與檔案雜湊，供 update_framework 判斷是否被修改
│   ├── mcp_config.json                     # [AI 工具] Antigravity 的專案 MCP 設定
│   ├── project.toml                        # [專案設定・各專案自訂] 語言、分層、品質門檻、指令、業務規則
│   └── scale-baseline.json
├── .cursor/                                # [Agent 轉接] Cursor 規則 (自動產生)
│   ├── rules/
│   │   └── 00-project-constitution.mdc
│   └── mcp.json
├── .github/                                # 【自動化護欄層】CI、PR 範本與 Copilot 入口
│   ├── workflows/                          # CI/CD 自動化檢查工作流程
│   │   └── ci.yml                          # 金鑰掃描、目錄樹檢查、程式審查與離線測試
│   └── copilot-instructions.md             # [Agent 轉接檔] GitHub Copilot 入口 (自動產生)
├── .vscode/
│   ├── extensions.json
│   ├── launch.json
│   ├── mcp.json
│   └── settings.json
├── .windsurf/                              # [Agent 轉接] Windsurf 規則 (自動產生)
│   └── rules/
│       └── 00-project-constitution.md
├── changelog.d/                            # [變更片段] 每個 commit 一個檔案，發版時合併進 CHANGELOG（SPEC-008）
│   └── _TEMPLATE.md
├── docs/                                   # 【工程知識庫】架構、規格、決策、已知問題、維運、規範
│   ├── adr/                                # [架構決策庫] 一決定一檔案
│   │   ├── 001-fastapi-mpremote-studio.md
│   │   ├── _TEMPLATE.md                    # ADR 範本 (tracker_cli 會套用)
│   │   └── DECISIONS.md                    # 架構決策總表
│   ├── architecture/                       # [系統架構與資料模型]
│   │   ├── ARCHITECTURE.md                 # 系統架構總覽 (手動) 與自動報告索引
│   │   └── PROJECT_TREE.md                 # 完整檔案結構樹 (自動產生)
│   ├── known-issues/                       # [已知問題庫] 一問題一檔案
│   │   ├── 001-gpt5-reasoning-empty-content.md
│   │   ├── _TEMPLATE.md                    # 已知問題範本 (tracker_cli 會套用)
│   │   └── KNOWN_ISSUES.md                 # 已知問題總表 (🔴/🟡/🟢)
│   ├── specs/                              # [功能規格書] PRD / API Contract
│   │   ├── _TEMPLATE.md                    # 規格範本
│   │   └── SPECS.md                        # 規格清單
│   ├── standards/                          # [工程規範] 依任務載入 (Progressive Disclosure)
│   │   ├── architecture/
│   │   │   ├── access_modes.md
│   │   │   ├── layers.md                   # 分層依賴與系統架構守則
│   │   │   ├── twelve_factor.md
│   │   │   └── workflow_parity.md
│   │   ├── coding/
│   │   │   ├── browser_automation.md
│   │   │   ├── code_review_zero_tolerance.md
│   │   │   ├── comments.md                 # 註解規範、Karpathy 原則、SOLID、DRY、Atomic
│   │   │   ├── crud.md
│   │   │   ├── data_guard.md
│   │   │   ├── external_services.md
│   │   │   ├── observability.md
│   │   │   ├── patterns.md
│   │   │   └── principles.md
│   │   ├── env/
│   │   │   ├── data_dir_layout.md
│   │   │   ├── icloud_rules.md
│   │   │   └── install_and_update.md
│   │   ├── security/
│   │   │   ├── baseline.md
│   │   │   ├── day_one.md
│   │   │   ├── owasp_top10.md
│   │   │   └── prompt_injection.md
│   │   ├── testing/
│   │   │   ├── empirical_evidence.md
│   │   │   ├── optional_tests.md
│   │   │   ├── sdd_bdd_tdd.md
│   │   │   └── virtual_testing.md
│   │   ├── web/
│   │   │   ├── fastapi_mcp.md
│   │   │   ├── modern_web_guidance.md
│   │   │   └── taste_design.md
│   │   ├── ENVIRONMENT_AND_DEPENDENCIES.md # uv / pnpm / Brewfile / 127.0.0.1 環境與依賴規範
│   │   ├── GIT_AND_VERSIONING.md           # Local Git、變更片段、發布與收尾規範
│   │   ├── LOCAL_AI_ENVIRONMENT.md
│   │   ├── MULTI_AGENT_COLLABORATION.md    # Agent 輪流接力：開工、交接、收尾與溯源
│   │   ├── PROJECT_RULES.md
│   │   ├── rules.lock.json
│   │   └── STANDARDS.md
│   ├── INTEGRATIONS.md                     # [AI 工具串接] Open WebUI、Claude Code / Desktop、Antigravity、OpenCode、Cursor、Ollama
│   ├── ROADMAP.md
│   └── TEMPLATE_FEEDBACK.md
├── firmware/
│   └── ssd1306.py
├── scripts/                                # 【專案腳本】agentctl.py 是框架的單一入口；其餘放本專案自己的腳本
│   └── agentctl.py                         # [單一入口] 轉呼叫 .agents/bin/agentctl.py
├── src/                                    # 【核心原始碼層】分層與依賴方向定義於 .agents/project.toml
│   └── esp32_ai_studio/
│       ├── adapters/
│       │   ├── __init__.py
│       │   ├── esp32_hardware.py
│       │   ├── esp32_serial.py
│       │   └── openai_codegen.py
│       ├── config/
│       │   ├── __init__.py
│       │   ├── logging_setup.py
│       │   ├── redaction.py
│       │   └── settings.py
│       ├── domain/
│       │   ├── __init__.py
│       │   └── models.py
│       ├── entrypoints/
│       │   ├── http/
│       │   │   ├── __init__.py
│       │   │   ├── API.md
│       │   │   ├── app.py
│       │   │   ├── middleware.py
│       │   │   ├── port_check.py
│       │   │   ├── schemas.py
│       │   │   └── server.py
│       │   ├── __init__.py
│       │   ├── cli.py
│       │   ├── mcp_server.py
│       │   └── wiring.py
│       ├── services/
│       │   ├── __init__.py
│       │   ├── greeting.py
│       │   └── studio.py
│       └── __init__.py
├── tests/                                  # 【測試層】單元與整合測試
│   ├── __init__.py
│   ├── test_api.py
│   ├── test_greeting.py
│   ├── test_mcp.py
│   ├── test_port_check.py
│   └── test_studio.py
├── web/
│   ├── app.js
│   ├── index.html
│   └── style.css
├── .editorconfig
├── .env.example                            # [設定範本] 環境變數清單與預設值說明
├── .gitignore                              # [版控排除] 排除依賴、機密 .env、憑證與執行期快取
├── .gitleaks.toml
├── .graphifyignore
├── .mcp.json                               # [AI 工具] Claude Code 的專案 MCP 設定（uv run <名稱>-mcp）
├── .python-version                         # [Python 版本釘選] 供 uv / pyenv / mise 自動讀取
├── AGENTS.md                               # [AI 協作憲法・唯一規則來源] 所有 AI Agent 共用的開發原則與 Skills 路由
├── CHANGELOG.md                            # [版本歷史] agentctl finish --tag 合併片段並發布版本
├── CLAUDE.md                               # [Agent 轉接檔] Claude Code 入口，匯入 AGENTS.md (自動產生)
├── GEMINI.md                               # [Agent 轉接檔] Gemini CLI 入口，指向 AGENTS.md (自動產生)
├── install.sh
├── opencode.json                           # [AI 工具] OpenCode 的專案設定（MCP）
├── pyproject.toml                          # [PEP 621 單一真相來源] Python 中繼資料、依賴分組、pytest 與 ruff 設定
└── README.md                               # [唯一 README] 專案入口、快速開始與文件索引
```
