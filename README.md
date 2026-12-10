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

## 可选 Docker Compose

机器有本地 Python 基础镜像时，可直接构建。外部端口为 `18930`，账本放在命名卷中。

```sh
docker compose up --build
```
