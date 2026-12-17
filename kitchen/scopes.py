from oauth2_provider.scopes import SettingsScopes

from .models import Agent


class AgentScopes(SettingsScopes):
    def get_available_scopes(self, application=None, request=None, *args, **kwargs):
        if application is None:
            return []
        return (
            Agent.objects.filter(application=application, is_bearer=False)
            .values_list("grants", flat=True)
            .first()
            or []
        )

    def get_default_scopes(self, application=None, request=None, *args, **kwargs):
        return self.get_available_scopes(application, request)
