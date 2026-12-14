from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import phone_login


class PhoneInput(serializers.Serializer):
    phone = serializers.RegexField(r"\A\+998[0-9]{9}\Z")


class CodeInput(serializers.Serializer):
    challenge_id = serializers.UUIDField()
    code = serializers.RegexField(r"\A[0-9]{6}\Z", trim_whitespace=False)


class RefreshInput(serializers.Serializer):
    refresh = serializers.CharField(max_length=2048, trim_whitespace=False)


class PhoneCommand(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    input = None

    def post(self, request):
        data = self.input(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(
            self.execute(data.validated_data, request.META.get("REMOTE_ADDR", "unknown")),
            headers={"Cache-Control": "private, no-store"},
        )


class RequestCode(PhoneCommand):
    input = PhoneInput

    def execute(self, data, ip):
        return phone_login.request_code(data["phone"], ip)


class VerifyCode(PhoneCommand):
    input = CodeInput

    def execute(self, data, ip):
        return phone_login.verify_code(data["challenge_id"], data["code"], ip)


class RefreshSession(PhoneCommand):
    input = RefreshInput

    def execute(self, data, ip):
        return phone_login.refresh_session(data["refresh"])


class Logout(PhoneCommand):
    input = RefreshInput

    def execute(self, data, ip):
        phone_login.revoke_session(data["refresh"])
        return {"status": "signed_out"}
