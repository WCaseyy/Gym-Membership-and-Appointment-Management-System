from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from config.exceptions import BusinessError
from .serializers import LoginSerializer, ProfileInputSerializer, UserSerializer


class CsrfView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"csrfToken": get_token(request)})


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(request, **serializer.validated_data)
        if user is None:
            raise BusinessError("invalid_credentials", "用户名或密码错误，或账户已停用。", 400)
        login(request, user)
        return Response({"user": UserSerializer(user).data, "csrfToken": get_token(request)})


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)


    def patch(self, request):
        user = request.user
        if user.role != user.Role.MEMBER:
            raise BusinessError("member_required", "仅会员可以修改个人资料。", 403)
        serializer = ProfileInputSerializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        for field, value in serializer.validated_data.items():
            setattr(user, field, value)
        user.save(update_fields=serializer.validated_data.keys())
        return Response(UserSerializer(user).data)


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response({"message": "已退出登录。"})
