# 数据与接口

时间使用赛季内统一时钟的整数分钟，费用采用整数分。区间端点包括在内。项目中的标识保留大小写，允许字母开头，随后使用字母、数字、连字符或下划线。报名表在赛季和棋手范围内唯一。棋手可以在不同赛季复用原有标识。

## 写入表单

| 路径 | 表单字段 | 回执 |
|---|---|---|
| `/members/enroll` | `season player club entered due max_fee anchor` | 报名信息。`anchor` 为 0 或 1。 |
| `/scores/card` | `id season first second official kind status played filed home away` | 归档赛果。一场赛果使用固定 ID。 |
| `/scores/batch` | `season cards` | 批次内的赛果 ID。该批次同账、同时提交。 |
| `/trials/book` | `session season entrant partner judge booked at cost` | 试局预约，裁判与两名棋手须不同。 |
| `/trials/file` | `season session judge at entrant_score partner_score` | 经裁判确认的赛果、确认时间和费用。 |
| `/permits/issue` | `season player mode hall registrar at bridge` | 已签注、证据来源和扫描码。人工签注用 `bridge: null`。 |
| `/floor/fixture` | `board season hall mode first second opens closes` | 签到桌的双人时段。 |
| `/floor/admit` | `season board first_mark second_mark at attendant` | 双人入桌回执及座次。 |

赛果 `kind` 取 `rated` 或 `friendly`，`status` 取 `accepted` 或 `void`。`filed` 是实际收录分钟，可以晚于 `played`。`home` 和 `away` 分别是 `first` 和 `second` 的棋局得分，持平时各记一局和棋。

签注和赛桌类型 `mode` 取 `ranked` 或 `home`。人工签注的证据记为签发柜台。用 `bridge` 引用正式试局时，试局要在签注生效前实际验收，费用记入该签注。棋手时间以报名表的 `entered` 到 `due` 为准，每份签注绑定本人、赛季、会场、赛制。社内桌的两名棋手须来自同一个棋社。预约的试局费用合计不得超过该棋手的报名预算。候赛桌可查看 `GET /floor/call-sheet`。

## 主要查询

| 路径 | 参数 | 视图 |
|---|---|---|
| `/members/reference` | `season` | 当前赛事主办方核定的参考棋手。 |
| `/league/review` | `season player at` | 报名证据核对：有效对手、到参考棋手的交手链、是否满足跨社积分桌及默认处置。 |
| `/scores/evidence` | `season limit` | 截点前有效正式赛果与排除数量。 |
| `/scores/player-cards` | `season player limit` | 从棋手本人角度整理的原始赛果。 |
| `/reports/standings` | `season cutoff` | 个体胜负与得失分。用 `[分子, 分母]` 表示结果比例。 |
| `/reports/balance` | `season cutoff` | 总场数、胜负、和棋和得失分对账。 |
| `/trials/evidence` | `season number cutoff` | 预约与该截点已出具的裁判回执。 |
| `/permits/desk` | `season player at` | 给定时点签注是否已发、有效或已用。 |
| `/book/pair-proof` | `season board` | 预订棋手、实际扫描绑定及冻结的双人回执。 |
| `/book/member-use` | `season player` | 棋手签注和实际占用的桌及位置。 |
| `/book/closeout` | `season hall start end` | 一段时间内真实入桌数、实收签注费用。 |

`GET /routes` 枚举全部读写接口。HTTP 成功使用 200，未知记录或路径使用 404，表单不合规使用 400。CLI 成功输出 JSON 到标准输出，表单与数据错误以退出码 2 和标准错误报告。

## 联赛流程

`league` 子命令把核对到入桌串成一条流程：先按 `/league/review` 重放截点前有效正式赛果，要求棋手至少与两位不同对手交手且交手链连到参考棋手；证据足够时经既有柜台签发积分桌注（有已验收试局时引用试局并记入其费用）、排定赛桌并完成双人签到，证据不足时不写任何数据，只返回默认处置。处置顺序为 `ranked`（可直接签积分桌）、`await_trial`（试局已预约待验收）、`trial`（截止与预算仍允许预约试局）、`practice`（退回社内练习注）。
