from django import template
from django.contrib import admin
from django.urls import reverse

from bookings.models import Booking
from config.admin_filters import ExpiringMemberships, TodayBookings, TodaySessions
from memberships.models import Membership
from scheduling.models import Session

register = template.Library()


@register.simple_tag
def admin_worklists(request):
    cards = []
    for model, worklist, unit in (
        (Session, TodaySessions, "场"),
        (Booking, TodayBookings, "条"),
        (Membership, ExpiringMemberships, "份"),
    ):
        model_admin = admin.site.get_model_admin(model)
        if model_admin.has_view_permission(request):
            url = reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_changelist")
            cards.append({
                "label": worklist.label,
                "count": worklist.match(model_admin.get_queryset(request)).count(),
                "url": f"{url}?{worklist.parameter_name}={worklist.key}",
                "unit": unit,
            })
    return cards
