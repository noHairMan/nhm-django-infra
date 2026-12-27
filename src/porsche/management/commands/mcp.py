import logging
import os

import httpx
from django.conf import settings
from django.core.management.base import BaseCommand
from drf_spectacular.settings import spectacular_settings


async def forward_authorization(request: httpx.Request) -> None:
    """把 MCP 调用方的 `Authorization` 头原样转发给后端 API，服务自身不保存任何凭据。"""
    from fastmcp.server.dependencies import get_http_request

    try:
        authorization = get_http_request().headers.get("authorization")
    except RuntimeError:  # 不在 HTTP 请求上下文中
        return
    if authorization:
        request.headers["Authorization"] = authorization


class Command(BaseCommand):
    # can use `npx @modelcontextprotocol/inspector uv run` for test
    help = "Run MCP server"

    def add_arguments(self, parser):
        parser.add_argument(
            "--base_url",
            dest="base_url",
            default="http://localhost:8000",
            type=str,
            help="backend server url",
        )
        parser.add_argument(
            "--host",
            dest="host",
            default="127.0.0.1",
            type=str,
            help="mcp server bind address",
        )
        parser.add_argument(
            "--port",
            dest="port",
            default=3002,
            type=int,
            help="mcp server port",
        )
        parser.add_argument(
            "--api_version",
            dest="api_version",
            default=settings.REST_FRAMEWORK["DEFAULT_VERSION"],
            type=str,
            help="mcp server api version",
        )

    def __init__(self, stdout=None, stderr=None, no_color=False, force_color=False):
        super().__init__(stdout, stderr, no_color, force_color)
        # 从 Django 设置中读取是否启用新解析器
        mcp_settings = getattr(settings, "FASTMCP", {})
        os.environ["FASTMCP_EXPERIMENTAL_ENABLE_NEW_OPENAPI_PARSER"] = str(
            getattr(mcp_settings, "ENABLE_NEW_OPENAPI_PARSER", False),
        )

    def handle(self, *args, **options):
        logging.config.dictConfig(settings.LOGGING)

        from fastmcp import FastMCP

        generator = spectacular_settings.DEFAULT_GENERATOR_CLASS(api_version=options["api_version"])
        openapi_spec = generator.get_schema(public=spectacular_settings.SERVE_PUBLIC)
        client = httpx.AsyncClient(
            base_url=options["base_url"],
            event_hooks={"request": [forward_authorization]},
        )
        mcp = FastMCP.from_openapi(
            openapi_spec=openapi_spec,
            client=client,
            name="MCP Server",
        )
        mcp.run(
            transport="streamable-http",
            host=options["host"],
            port=options["port"],
            log_level=settings.LOG_LEVEL,
        )
