from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import EventViewSet, RegistrationViewSet, RegisterUserView

router = DefaultRouter()
router.register(r"events", EventViewSet, basename="event")
router.register(r"registrations", RegistrationViewSet, basename="registration")

urlpatterns = router.urls + [
    path('auth/register/', RegisterUserView.as_view(), name='register_user'),
]