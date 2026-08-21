from django.contrib.auth import get_user_model
from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from .models import Event, Registration


User = get_user_model()


class EventSerializer(serializers.ModelSerializer):
    organizer = serializers.ReadOnlyField(source="organizer.username")
    spots_remaining = serializers.ReadOnlyField()
    is_full = serializers.ReadOnlyField()

    class Meta:
        model = Event
        fields = [
            "id",
            "title",
            "description",
            "location",
            "start_time",
            "end_time",
            "capacity",
            "organizer",
            "is_paid",
            "price",
            "spots_remaining",
            "is_full",
            "created_at",
        ]
        read_only_fields = ["id", "organizer", "created_at"]

    def validate(self, attrs):
        """
        Mirrors the model-level clean() so DRF returns a clean 400 with a
        field-level error instead of surfacing a raw ValidationError from
        Event.save() -> full_clean().
        """
        is_paid = attrs.get(
            "is_paid", getattr(self.instance, "is_paid", False)
        )
        price = attrs.get("price", getattr(self.instance, "price", None))
        start_time = attrs.get(
            "start_time", getattr(self.instance, "start_time", None)
        )
        end_time = attrs.get("end_time", getattr(self.instance, "end_time", None))

        if is_paid and (price is None or price <= 0):
            raise serializers.ValidationError(
                {"price": "Paid events must have a price greater than zero."}
            )
        if not is_paid and price is not None:
            raise serializers.ValidationError(
                {"price": "Free events must not have a price set."}
            )
        if start_time and end_time and end_time <= start_time:
            raise serializers.ValidationError(
                {"end_time": "end_time must be after start_time."}
            )
        return attrs


class RegistrationSerializer(serializers.ModelSerializer):
    user = serializers.ReadOnlyField(source="user.username")
    event_title = serializers.ReadOnlyField(source="event.title")

    class Meta:
        model = Registration
        fields = [
            "id",
            "event",
            "event_title",
            "user",
            "status",
            "payment_status",
            "amount_paid",
            "payment_reference",
            "registered_at",
        ]
        read_only_fields = [
            "id",
            "user",
            "event_title",
            "status",
            "payment_status",
            "amount_paid",
            "payment_reference",
            "registered_at",
        ]

    def validate_event(self, event):
        if event.is_full:
            raise serializers.ValidationError(
                "This event has reached its capacity."
            )
        return event




class UserRegistrationSerializer(serializers.ModelSerializer):
    """
    Public sign-up serializer. Creates a new User account.
    Password is validated using Django's built-in password validators
    and is write-only so it's never echoed back in the response.
    """

    password = serializers.CharField(
        write_only=True, style={"input_type": "password"}
    )

    class Meta:
        model = User
        fields = ["id", "username", "email", "password"]
        extra_kwargs = {
            "email": {"required": True},
        }

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("This username is already taken.")
        return value

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "An account with this email already exists."
            )
        return value

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)