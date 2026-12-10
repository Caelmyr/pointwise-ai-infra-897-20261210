# 冬季训练赛果

`members.json` 是当班的报名预置，每个对象可单独送到 `/members/enroll`。`member-a.json` 是单张报名表。

`matched-cycle.json` 与 `separate-tables.json` 各自是一份完整历史赛果表。用两个不同的本地账本装载同样的报名预置，每本账通过 `/scores/batch` 收其中一份。两份样例均有一张 C 与 B 的友谊局，和四张正式赛果。`/reports/standings` 可查看截止分钟 100 的赛果汇总，`/scores/evidence` 可查看正式赛果原件。

`trial-c.json` 和 `trial-result.json` 分别是裁判试局预约和结果，供 `/trials/book` 与 `/trials/file` 使用。预约分钟 100，出赛和验收分钟 135，费用 180 分。用 `GET /trials/evidence` 以不同截点查看赛果何时可见。
