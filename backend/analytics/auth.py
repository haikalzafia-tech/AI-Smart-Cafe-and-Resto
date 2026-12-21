"""Token admin dengan masa berlaku. Token yang lewat ADMIN_TOKEN_JAM dihapus dan admin harus login ulang."""

from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed


def masa_token():
    return timedelta(hours=int(getattr(settings, "ADMIN_TOKEN_JAM", 12)))


def token_kedaluwarsa(token):
    return timezone.now() - token.created > masa_token()


class TokenKedaluwarsaAuthentication(TokenAuthentication):
    def authenticate_credentials(self, key):
        user, token = super().authenticate_credentials(key)
        if token_kedaluwarsa(token):
            token.delete()
            raise AuthenticationFailed("Sesi admin sudah berakhir, silakan login lagi.")
        return user, token
