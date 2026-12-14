from uuid import UUID

from django.conf import settings
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from .phone_login import active_sessions


class BookingAuthentication(TokenAuthentication):
    keyword = "Bearer"

    def authenticate_credentials(self, key):
        if "." not in key:
            if settings.ALLOW_DEMO_TOKENS:
                return super().authenticate_credentials(key)
            raise AuthenticationFailed("A valid session is required.")
        jwt = JWTAuthentication()
        token = jwt.get_validated_token(key.encode())
        user = jwt.get_user(token)
        try:
            session_id = UUID(token["sid"])
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise AuthenticationFailed("A valid session is required.") from exc
        if not active_sessions(user.pk).filter(pk=session_id).exists():
            raise AuthenticationFailed("A valid session is required.")
        return user, token
