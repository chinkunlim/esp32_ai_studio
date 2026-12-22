# changelog.d 片段範本

每個變更一個片段檔，由 `agentctl commit` 自動建立；`agentctl finish --tag` 發版時合併進
`CHANGELOG.md` 並刪除（SPEC-008、ADR-010）。平行工作的 session 各寫各的檔案，不會衝突。

格式：第一行 `### Added|Changed|Fixed|...`，第二行 `- 摘要`。請勿手動合併。

```markdown
### Added
- feat(scope): what changed (by `@agent`)
```
