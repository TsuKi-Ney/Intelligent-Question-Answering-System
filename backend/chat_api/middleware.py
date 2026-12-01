from django.http import JsonResponse


class RequireChatAuthenticationMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/") and not request.path.startswith("/api/accounts/"):
            if not request.user.is_authenticated:
                return JsonResponse({"success": False, "error": "请先登录。"}, status=401)
        return self.get_response(request)
