# nhm-django-infra

[简体中文](/docs/README.zh.md) | [English](/docs/README.en.md) | [日本語](/docs/README.ja.md) | [繁体中文](/docs/README.zh-TW.md)

[![Python Version](https://img.shields.io/badge/python-3.12%20%7C%203.13%20%7C%203.14%20%7C%203.15-blue.svg)](https://www.python.org/downloads/)
![GitHub Actions Workflow Status](https://img.shields.io/github/actions/workflow/status/noHairMan/nhm-django-infra/build.yml)
[![Coverage badge](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/noHairMan/nhm-django-infra/python-coverage-comment-action-data/endpoint.json)](https://htmlpreview.github.io/?https://github.com/noHairMan/nhm-django-infra/blob/python-coverage-comment-action-data/htmlcov/index.html)
![GitHub License](https://img.shields.io/github/license/noHairMan/nhm-django-infra)


一个用于后端服务的轻量级 Django 5 + Django REST framework 脚手架，包含以下特性：

- 健康检查接口：GET /api/health/
- 统一的 API 响应结构（code/data/message）与全局异常处理
- 默认使用 SQLite；可选 PostgreSQL 配置（预留 psycopg 连接池示例）和 Redis 示例
- 基于 Dynaconf 的环境变量配置（支持 .env）
- 提供 Gunicorn 配置与 Docker 示例
- 推荐使用 uv 进行依赖管理
- 支持 OpenAPI 3（自定义 AutoSchema，集成 PyYAML），便于生成与发布接口规范
- 提供权限示例与内置 FilterBackend（search / ordering）以支持筛选与排序
- 提供简洁的请求/测试工具（request_client），便于联调与自动化

## 项目结构（简要）

- deployment/
    - Dockerfile（基于 python:3.13-slim，内置 uv + gunicorn）
    - docker-compose.yaml（PostgreSQL、Redis 与应用）
    - gunicorn.py（wsgi_app=porsche.wsgi:application）
    - postgres/（初始化脚本与 postgres.conf）
- src/
    - manage.py
    - porsche/
        - settings.py（已启用 Dynaconf：APP 名称 "porsche"）
        - urls.py（API 路径前缀 /api/）
        - api/endpoints/（健康检查示例）
        - core/restframework（DRF 包装：Request/Response、异常、mixins 等）

## 环境要求

- Python 3.12+
- SQLite（默认；开箱即用）
- 可选：PostgreSQL 17+、Redis、Docker 与 Docker Compose
- uv 或 pip

## 配置（Dynaconf）

- 环境变量前缀：PORSCHE_
- 支持在项目根目录放置 .env 文件

示例 .env：

```
# docker-compose 的 Postgres 示例
POSTGRES_DB=porsche
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_INITDB_ARGS=--encoding=UTF8 --locale=en_US.utf8

# Django / Dynaconf（PORSCHE_*）
# 重要：生产环境请覆盖 SECRET_KEY（docker compose 启动时必填）
PORSCHE_SECRET_KEY=your-secret-key
PORSCHE_DEBUG=true

# PostgreSQL 连接（设置了 HOST 时启用，否则回退到 SQLite）
PORSCHE_DATABASES__postgres__ENGINE=django.db.backends.postgresql
PORSCHE_DATABASES__postgres__NAME=porsche
PORSCHE_DATABASES__postgres__USER=postgres
PORSCHE_DATABASES__postgres__PASSWORD=postgres
PORSCHE_DATABASES__postgres__HOST=127.0.0.1
PORSCHE_DATABASES__postgres__PORT=5432

# 可选的连接池占位示例
# PORSCHE_DATABASES__postgres__OPTIONS__pool__min_size=4
# PORSCHE_DATABASES__postgres__OPTIONS__pool__max_size=20

# 可选 Redis
# PORSCHE_REDIS_HOST=127.0.0.1
# PORSCHE_REDIS_PORT=6379
# PORSCHE_REDIS_USER=default
# PORSCHE_REDIS_PASSWORD=your-password
```

说明：

- 默认：DEBUG=false，ALLOWED_HOSTS=["*" ]，示例 SECRET_KEY —— 生产环境务必覆盖。
- Dynaconf 的嵌套键使用双下划线 "__"，例如 PORSCHE_DATABASES__postgres__HOST。
- REST_FRAMEWORK 使用 QueryParameterVersioning（默认版本=1）；默认 URL 前缀不包含版本；API 版本号可从 settings 动态获取。

## 本地快速开始

使用 uv（推荐）：

1) 安装 uv（https://docs.astral.sh/uv/）
2) 在项目根目录执行：
    - 同步依赖：`uv sync`
    - 激活虚拟环境：`source .venv/bin/activate`（或直接使用 `uv run`）
3) 数据库：
    - 使用本地 Postgres（创建 porsche 数据库并设置 .env），或
    - 使用 Docker Compose 启动 Postgres（见下文）
4) 迁移并启动：
    - `uv run python src/manage.py migrate`
    - `uv run python src/manage.py runserver 0.0.0.0:8000`
    - 或 `PYTHONPATH=src uv run gunicorn -c deployment/gunicorn.py`

使用 pip：

1) `python -m venv .venv && source .venv/bin/activate`
2) `pip install -U pip` 后安装依赖（更推荐使用 uv）
3) 迁移和启动同上

可选：创建超级用户

```
uv run python src/manage.py createsuperuser
```

## Docker Compose

compose 会启动 PostgreSQL、Redis 和应用三个服务：

1) 在项目根目录准备 .env：

```
POSTGRES_DB=porsche
POSTGRES_USER=postgres
POSTGRES_PASSWORD=change-me
POSTGRES_INITDB_ARGS=--encoding=UTF8 --locale=en_US.utf8
PORSCHE_SECRET_KEY=a-long-random-string
REDIS_PASSWORD=another-random-string
```

2) 启动（在项目根目录执行）：

```
docker compose --env-file .env -f deployment/docker-compose.yaml up -d --build
```

3) 应用映射到 8000 端口；PostgreSQL（5432）和 Redis（6379）只绑定到 127.0.0.1；数据与配置挂载在 deployment/ 下。

- 健康检查：镜像健康检查路径为 `/api/health/`，可用于容器编排的 liveness/readiness。

## 构建应用镜像（可选）

```
# 在项目根目录（Docker 24+）执行
docker build -f deployment/Dockerfile -t nhm-django-infra:latest .

# 运行示例
docker run --rm -p 8000:8000 \
  --env-file .env \
  nhm-django-infra:latest
```

说明：

- 构建时依赖来自 uv.lock 与 pyproject.toml。
- 入口为 gunicorn。
- 若要连接 compose 中的 Postgres，请确保网络可达并正确设置 PORSCHE_DATABASES__... 环境变量。

## API 示例

健康检查：

- 路径：`GET /api/health/`
- 响应（统一结构）：

```json
{
  "code": 0,
  "data": {
    "app": "porsche",
    "version": "1.0.0"
  },
  "message": "SUCCESS"
}
```

- Curl：

```bash
curl -s http://127.0.0.1:8000/api/health/
# 使用 QueryParameterVersioning
curl -s "http://127.0.0.1:8000/api/health/?version=1"
```

在 src/porsche/api/endpoints/ 下添加更多接口，并在 src/porsche/urls.py 中进行聚合。

### 过滤、排序与权限

- 过滤/搜索：支持 `?search=关键字`
- 排序：支持 `?ordering=字段` 或 `?ordering=-create_time`
- 所有接口默认要求登录（健康检查除外）。管理员指内置 `admin` 角色或超级用户：
    - 公司、标签：登录可读，仅管理员可写
    - 用户：仅管理员可创建和删除；普通用户只能查看、修改自己，且不能修改自己的角色
    - 角色：登录可读
- 权限类位于 `porsche/core/restframework/permissions.py`
- 首个管理员：`uv run python src/manage.py createsuperuser`

### MCP 服务

`uv run python src/manage.py mcp --base_url http://localhost:8000` 默认监听 `127.0.0.1:3002`，可用 `--host` 修改。MCP 客户端请求中的 `Authorization` 头会原样转发给 API，权限与调用方一致，服务本身不保存凭据。

### OpenAPI 3 与 Schema

- 已采用 OpenAPI 3，自定义 AutoSchema 并集成 PyYAML，便于导出与发布 API 规范
- 如需生成或暴露接口规范，可在项目中扩展对应路由/命令，参考 `porsche/core/restframework`

## 日志与异常

- 日志：输出到 stdout（console handler），详见 settings.LOGGING
- 异常：由 porsche.core.restframework.views.exception_handler 统一处理并返回结构化响应（code/data/message）

## 测试与覆盖率

基础测试位于 src/porsche/tests/。使用 Django 自带测试运行器（无需 pytest）。

- 前置：安装依赖并激活虚拟环境（推荐 uv）
    - `uv sync && source .venv/bin/activate`
    - 如测试需要 DB，确保 Postgres 可用，或按下文通过 compose 启动

- 运行全部测试：
    - `uv run python src/manage.py test porsche`
    - 或 `python src/manage.py test porsche`

- 使用 tox 进行多版本本地测试：
    - 前置：`pip install tox` (配置已集成 `tox-uv`)
    - 运行所有支持的版本 (py312, py313, py314)：`tox`
    - 运行指定版本：`tox -e py313`

- 运行指定包/模块/用例：
    - `uv run python src/manage.py test porsche.tests.core`
    - `uv run python src/manage.py test porsche.tests.core.django.db.models.base`
    - `uv run python src/manage.py test porsche.tests.core.django.db.models.base.TestPorscheModel.test_create_model`

- 覆盖率：
    - `uv run coverage run src/manage.py test porsche`
    - `uv run coverage report`
    - `uv run coverage html`（输出到 htmlcov/）

- CI 与覆盖率合并：已在 CI 中进行多 Python 版本测试并合并覆盖率数据。页面顶部徽章与链接指向合并后的报告，便于统一查看。

示例：在测试中可使用 `PorscheAPITestCase` 的 `request_client` 提供的 `RequestsClient` 进行外部请求模拟：

```python
from porsche.core.restframework.test import PorscheAPITestCase


class TestSomething(PorscheAPITestCase):
    def test_request(self):
        resp = self.request_client.get("http://localhost:8000/api/health/")
        self.assertEqual(resp.status_code, 200)
```

## 常见问题（FAQ）

1) 数据库连接问题？

- 确认 Postgres 正在运行，且凭据匹配（compose 使用 .env）
- 检查 PORSCHE_DATABASES__postgres__HOST/PORT/USER/PASSWORD
- 在容器环境中运行时，确保网络连通

2) SECRET_KEY 与 DEBUG？

- 生产环境请设置强随机的 PORSCHE_SECRET_KEY，并设置 PORSCHE_DEBUG=false

3) 语言/时区？

- 默认：LANGUAGE_CODE=en-us，TIME_ZONE=UTC；可通过 Dynaconf 覆盖（如 PORSCHE_LANGUAGE_CODE / PORSCHE_TIME_ZONE）

## 许可证

MIT License — 见 [LICENSE](../LICENSE)

## 参考

- Django: https://docs.djangoproject.com/
- Django REST framework: https://www.django-rest-framework.org/
- Dynaconf: https://www.dynaconf.com/
- psycopg: https://www.psycopg.org/
- uv: https://docs.astral.sh/uv/

## 待办
