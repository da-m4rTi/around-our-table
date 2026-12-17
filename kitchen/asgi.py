import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "kitchen.settings")
from django.core.asgi import get_asgi_application

web = get_asgi_application()

from .tools import server

mcp_app = server.streamable_http_app()


async def application(scope, receive, send):
    path = scope.get("path", "")
    if (
        scope["type"] == "lifespan"
        or path == "/mcp"
        or path.startswith("/.well-known/oauth-protected-resource")
    ):
        return await mcp_app(scope, receive, send)
    return await web(scope, receive, send)
