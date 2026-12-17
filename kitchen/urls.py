from django.urls import path

from . import oauth, views

urlpatterns = [
    path("", views.index),
    path("api/state", views.api),
    path("api/photo", views.photo),
    path("api/photo/<int:pk>", views.photo),
    path("healthz", views.health),
    path("oauth/authorize", oauth.authorize),
    path("oauth/register", oauth.register),
    path("oauth/token", oauth.token),
    path(".well-known/oauth-authorization-server", oauth.metadata),
]
