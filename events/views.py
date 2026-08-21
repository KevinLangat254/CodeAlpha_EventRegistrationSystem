from django.db import transaction
from rest_framework import permissions, status, viewsets, generics
from rest_framework.decorators import action,api_view, permission_classes
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from .models import Event, Registration
from .serializers import EventSerializer, RegistrationSerializer, UserRegistrationSerializer


class IsOrganizerOrReadOnly(permissions.BasePermission):
    """
    Anyone can read (list/retrieve) events. Only authenticated users can
    create events; only the organizer who owns an event can update/delete it.
    """

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user and request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.organizer_id == request.user.id or request.user.is_staff


class EventViewSet(viewsets.ModelViewSet):
    """
    list/retrieve  -> public
    create/update/delete -> authenticated organizer
    register (custom action) -> authenticated user
    """

    queryset = Event.objects.all()
    serializer_class = EventSerializer
    permission_classes = [IsOrganizerOrReadOnly]

    def perform_create(self, serializer):
        serializer.save(organizer=self.request.user)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[permissions.IsAuthenticated],
    )
    def register(self, request, pk=None):
        """
        POST /api/events/<id>/register/

        Creates a Registration for the current user.
        - Free events are confirmed immediately.
        - Paid events are created as 'pending' and require a follow-up
          payment step (see the payments app / Registration.pay action).
        """
        event = self.get_object()

        if event.is_full:
            return Response(
                {"detail": "This event has reached its capacity."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if Registration.objects.filter(event=event, user=request.user).exists():
            return Response(
                {"detail": "You are already registered for this event."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            if event.is_paid:
                registration = Registration.objects.create(
                    event=event,
                    user=request.user,
                    status=Registration.Status.PENDING,
                    payment_status=Registration.PaymentStatus.PENDING,
                )
            else:
                registration = Registration.objects.create(
                    event=event,
                    user=request.user,
                    status=Registration.Status.CONFIRMED,
                    payment_status=Registration.PaymentStatus.NOT_REQUIRED,
                )

        serializer = RegistrationSerializer(registration)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class RegistrationViewSet(viewsets.ModelViewSet):
    """
    A user can only see and manage their own registrations.
    Cancellation is a soft delete (status -> 'cancelled'), not a hard
    delete, so history and payment records are preserved.
    """

    serializer_class = RegistrationSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "post", "delete", "head", "options"]

    def get_queryset(self):
        return Registration.objects.filter(user=self.request.user)

    def destroy(self, request, *args, **kwargs):
        registration = self.get_object()

        if registration.status == Registration.Status.CANCELLED:
            return Response(
                {"detail": "Registration is already cancelled."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        registration.status = Registration.Status.CANCELLED
        registration.save(update_fields=["status"])
        serializer = self.get_serializer(registration)
        return Response(serializer.data, status=status.HTTP_200_OK)

class RegisterUserView(generics.GenericAPIView):
    """
    POST /api/auth/register/
    Public sign-up endpoint. Creates a new user account and returns an
    auth token immediately.
    """
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token, _ = Token.objects.get_or_create(user=user)

        return Response(
            {
                "user": {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                },
                "token": token.key,
            },
            status=status.HTTP_201_CREATED,
        )