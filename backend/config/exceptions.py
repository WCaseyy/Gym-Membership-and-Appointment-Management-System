from django.http import JsonResponse
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler as drf_exception_handler


class BusinessError(APIException):
    def __init__(self, code, message, status=409):
        self.status_code = status
        super().__init__(detail=message, code=code)


def exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is not None:
        detail = response.data
        if isinstance(detail, dict) and "detail" in detail:
            message = str(detail["detail"])
            code = getattr(detail["detail"], "code", "request_failed")
        else:
            message, code = "请检查提交的字段。", "validation_error"
        response.data = {"error": {"code": code, "message": message, "fields": detail}}
    return response


def csrf_failure(request, reason=""):
    return JsonResponse({"error": {"code": "csrf_failed", "message": "会话校验失败，请刷新页面后重试。"}}, status=403)
