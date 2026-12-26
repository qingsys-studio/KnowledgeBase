# 秘书汇报

调用 `secretary_scan`（或 CLI `kb secretary check-due`）。没有明确指令时只汇报，不改文件。

## 格式

- 到期 `review` 的 `open`
- 超过 14 天未动的 `open`
- `general/` 同主题满 2–3 篇：建议升类，先提案
- 头尾状态冲突
- 空队列时直接说没有待收尾

点名某条再 `read_knowledge`，只摘标题、状态和关键句。

## 边界

只建议，不擅自覆盖定论、改状态或归档。AI 分析不混改用户原始记录。不把 `03-clips` 写成定论。
