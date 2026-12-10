# 棋社赛果与入桌登记

## 本机测试与命令行

Python 3.11，标准库即可运行。从项目目录执行以下命令。

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
PYTHONPATH=src python3 -m clubpair demo
PYTHONPATH=src python3 -m clubpair bench --games 1200
PYTHONPATH=src python3 -m clubpair fuzz --games 1800 --seed 31 --chunks 7
```

`demo` 用临时账本完成一次正式双人签到，重开后核对回执和座位。`bench` 计时范围为内存中的精确赛果汇总。`fuzz` 对同批赛果乱序分段，再检查分段汇总和单次汇总是否一致。

## 登记与查询

`send` 读取一份 JSON 表单。`read` 输出一份台账。把表单和账本路径分别传入，多次运行会继续使用同一个账本。

```sh
PYTHONPATH=src python3 -m clubpair --book var/chess.db read /routes
PYTHONPATH=src python3 -m clubpair --book var/chess.db send /members/enroll examples/member-a.json
PYTHONPATH=src python3 -m clubpair --book var/chess.db read /members/groups season=winter cutoff=100
PYTHONPATH=src python3 -m clubpair --book var/chess.db serve --port 18930
```

HTTP 使用相同的路径，写入使用 JSON 请求体，查询使用 URL 参数。`GET /healthz` 可确认账本版本和状态。参见 [接口说明](docs/SPEC.md) 和 [设计](docs/DESIGN.md)。

## 冬季小联赛：从核对到入桌

`league` 子命令串起报名证据核对与双人入桌：先按分钟重放有效正式赛果，要求棋手至少与两位不同对手交手、且交手链连到主办方参考棋手，再经既有柜台签注、排桌并签到。证据不足时不写任何数据，只返回默认处置（可预约试局为 `trial`，已预约待验收为 `await_trial`，否则退回社内练习注 `practice`）。以 examples 建两份账本（甲 `matched-cycle`，乙 `separate-tables`）：

```sh
export PYTHONPATH=src
mkdir -p var/enroll
python3 - <<'EOF'
import json, pathlib
out = pathlib.Path('var/enroll')
for form in json.load(open('examples/members.json', encoding='utf-8')):
    (out / (form['player'] + '.json')).write_text(json.dumps(form), encoding='utf-8')
EOF
for book in jia yi; do
  for form in var/enroll/*.json; do
    python3 -m clubpair --book var/$book.db send /members/enroll "$form" > /dev/null
  done
done
python3 -m clubpair --book var/jia.db send /scores/batch examples/matched-cycle.json
python3 -m clubpair --book var/yi.db send /scores/batch examples/separate-tables.json
```

分钟 100 时两份账本战绩相同（A、B、C、D 各一胜一负），但核对结论不同。甲的 C 证据充分，当日签正式注并与 A 在 `League` 积分桌签到：

```sh
python3 -m clubpair --book var/jia.db read /league/review season=winter player=C at=100
python3 -m clubpair --book var/jia.db league --player C --at 100 --board L1
python3 -m clubpair --book var/jia.db read /book/pair-proof season=winter board=L1
```

乙的 C 在分钟 100 只有一位有效对手，默认处置为裁判试局；预约本身不足以签正式注，验收后重新核对才签发：

```sh
python3 -m clubpair --book var/yi.db read /league/review season=winter player=C at=100
python3 -m clubpair --book var/yi.db send /trials/book examples/trial-c.json
python3 -m clubpair --book var/yi.db send /trials/file examples/trial-result.json
python3 -m clubpair --book var/yi.db read /league/review season=winter player=C at=135
python3 -m clubpair --book var/yi.db league --player C --at 135 --board L1
python3 -m clubpair --book var/yi.db read /book/closeout season=winter hall=League start=100 end=150
```

`tests/test_league.py` 覆盖同一流程的现场边界：同场同赛制但属于另一位玩家（D2）的真注会被整桌拒绝，正确两张注重开账本后重送仍读回同一张双人回执与原来两个座次。

## 可选 Docker Compose

机器有本地 Python 基础镜像时，可直接构建。外部端口为 `18930`，账本放在命名卷中。

```sh
docker compose up --build
```
