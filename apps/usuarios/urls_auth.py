from django.urls import path

from .views import LoginView, LogoutView, MeView, RefreshView, VerifyView

urlpatterns = [
    path("login/", LoginView.as_view(), name="auth-login"),
    path("refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("verify/", VerifyView.as_view(), name="auth-verify"),
    path("me/", MeView.as_view(), name="auth-me"),
]
