from django.conf import settings
from django.http import JsonResponse
from django.urls import path
from django.views.decorators.csrf import csrf_exempt
from oauth2_provider.views import TokenView

from . import views


def metadata(request):
    return JsonResponse(
        dict(
            issuer=settings.ORIGIN,
            token_endpoint=settings.ORIGIN + "/oauth/token",
            response_types_supported=[],
            grant_types_supported=["client_credentials"],
            scopes_supported=list(settings.OAUTH2_PROVIDER["SCOPES"]),
            token_endpoint_auth_methods_supported=[
                "client_secret_basic",
                "client_secret_post",
            ],
        )
    )


@csrf_exempt
def token(request):
    if (
        request.method != "POST"
        or request.POST.get("grant_type") != "client_credentials"
        or request.POST.getlist("resource") not in ([], [settings.ORIGIN + "/mcp"])
    ):
        return JsonResponse({"error": "invalid_target"}, status=400)
    return TokenView.as_view()(request)


urlpatterns = [
    path("", views.index),
    path("api/state", views.api),
    path("api/photo", views.photo),
    path("api/photo/<int:pk>", views.photo),
    path("healthz", views.health),
    path("oauth/token", token),
    path(".well-known/oauth-authorization-server", metadata),
]
