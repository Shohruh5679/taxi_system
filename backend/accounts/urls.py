from django.urls import path

from . import views


urlpatterns = [
    path("otp/request/", views.RequestCode.as_view()),
    path("otp/verify/", views.VerifyCode.as_view()),
    path("refresh/", views.RefreshSession.as_view()),
    path("logout/", views.Logout.as_view()),
]
