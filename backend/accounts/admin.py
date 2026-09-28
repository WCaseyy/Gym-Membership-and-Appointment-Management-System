from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


@admin.register(User)
class GymUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("健身房身份", {"fields": ("display_name", "role")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("健身房身份", {"fields": ("display_name", "role")}),)
    list_display = ("username", "display_name", "role", "is_active", "is_staff")
    list_filter = ("role", "is_active", "is_staff")
