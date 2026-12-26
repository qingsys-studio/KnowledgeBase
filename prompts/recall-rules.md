# 检索召回

先 `recall`，必要时再 `read_knowledge`。不要凭记忆回答库内事实。默认排除 `99-archive/`、`00-clip-buffer/`、README、PROFILE。

## 分层返回

1. `01-confirmed`：当作已确认事实
2. `02-ideas`：标明未定案
3. `03-clips`：标明外部参考；`settled` 只表示已归类留存

指出互相矛盾或可能过期的条目。未命中就说未命中，不编造。

## 顺带

末尾最多 0–2 条到期 `review` 或超过 14 天未动的 `open`。没有就不要硬凑。可调用 `secretary_scan`，只摘最急的。
