# 地图志愿编辑器的提示策略的操作演示

在工程根目录对新库运行 `python3 -m service --db state/demo.sqlite3 demo`。输出逐步列出结构化响应。使用 `python3 -m service actions` 获取其余操作，`assign-editor-hint` 是一个可单独调用的业务入口。按下表准备前置状态后，再执行该动作。

| 步骤 | 动作 | 核对字段或状态 |
| --- | --- | --- |
| 1 | `stage-hint-experiment` | `version` |
| 2 | `activate-hint-experiment` | `version`、`epoch` |
| 3 | `register-hint-channel` | `generation`、`enabled` |
| 4 | `report-editor-availability` | `generation`、`sequence` |
| 5 | `register-hint-channel` | `generation`、`enabled` |
| 6 | `report-editor-availability` | `generation`、`sequence` |
| 7 | `assign-editor-hint` | `epoch`、`chosen` |
| 8 | `report-editor-availability` | HTTP 409 |
| 9 | `log-hint-result` | `key`、`version`、`outcome` |
| 10 | `review-feedback` | `circuit` |
| 11 | `assign-editor-hint` | `chosen` |
| 12 | `review-attribution` | 业务成功 |
| 13 | `register-hint-channel` | `enabled` |
| 14 | `report-editor-availability` | HTTP 409 |
| 15 | `assign-editor-hint` | `chosen` |
| 16 | `review-cohorts` | 业务成功 |
