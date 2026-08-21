from django.contrib import admin

from .models import Event, Registration


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "organizer",
        "start_time",
        "capacity",
        "confirmed_count",
        "is_paid",
        "price",
    )
    list_filter = ("is_paid", "start_time")
    search_fields = ("title", "location", "organizer__username")
    autocomplete_fields = ("organizer",)


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = (
        "event",
        "user",
        "status",
        "payment_status",
        "amount_paid",
        "registered_at",
    )
    list_filter = ("status", "payment_status")
    search_fields = ("event__title", "user__username", "payment_reference")
    autocomplete_fields = ("event", "user")
