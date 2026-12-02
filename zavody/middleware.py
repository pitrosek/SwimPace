from django.shortcuts import redirect
from django.urls import reverse

from .models import ProfilUctu


class PasswordChangeRequiredMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            must_change_password = ProfilUctu.objects.filter(
                uzivatel_id=request.user.pk,
                vyzaduje_zmenu_hesla=True,
            ).exists()
            allowed_paths = {reverse("change_password"), reverse("logout")}
            if must_change_password and request.path_info not in allowed_paths:
                return redirect("change_password")

        return self.get_response(request)
