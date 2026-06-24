from django.contrib.auth import authenticate, login, logout
from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect(_post_login_url(request.user))

    error = None
    if request.GET.get("error") == "unauthorized":
        error = "You do not have permission to access that page."

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            next_url = request.POST.get("next") or request.GET.get("next") or _post_login_url(user)
            return redirect(next_url)
        error = "Invalid email or password. Please try again."

    return render(request, "auth/login.html", {
        "error": error,
        "next": request.GET.get("next", ""),
    })


def logout_view(request):
    logout(request)
    return redirect("/login/")


def _post_login_url(user):
    if user.is_admin_user:
        return "/admin-portal/"
    return "/staff/"
