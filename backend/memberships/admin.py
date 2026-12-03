from django import forms
from django.contrib import admin, messages
from django.utils import timezone
from config.admin_filters import ExpiringMemberships
from config.exceptions import BusinessError
from .models import Membership, MembershipPlan, PlanService
from .services import grant_membership, renew_membership, revoke_membership


class MembershipAdminOnly:
    def has_module_permission(self, request):
        u = request.user
        return u.is_active and u.is_staff and (u.is_superuser or u.role == "admin")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False


class PlanServiceInline(admin.TabularInline):
    model = PlanService
    extra = 1

    def has_add_permission(self, request, obj=None):
        return not obj or not obj.sealed_at

    def has_change_permission(self, request, obj=None):
        return not obj or not obj.sealed_at

    def has_delete_permission(self, request, obj=None):
        return not obj or not obj.sealed_at

    def get_readonly_fields(self, request, obj=None):
        return ("service",) if obj and obj.sealed_at else ()


@admin.register(MembershipPlan)
class PlanAdmin(MembershipAdminOnly, admin.ModelAdmin):
    list_display = ("name", "duration_days", "is_active", "sealed_at")
    list_filter = ("is_active",)
    search_fields = ("name",)
    inlines = [PlanServiceInline]

    def get_readonly_fields(self, request, obj=None):
        return ("name", "duration_days", "description", "sealed_at") if obj and obj.sealed_at else ("sealed_at",)


class GrantForm(forms.ModelForm):
    class Meta:
        model = Membership
        fields = ("member", "plan", "starts_at")

    def clean_plan(self):
        plan = self.cleaned_data["plan"]
        if not plan.is_active or not plan.services.exists():
            raise forms.ValidationError("请选择已启用且配置了服务的套餐。")
        return plan


class RevokeForm(forms.Form):
    reason = forms.CharField(label="撤销原因", max_length=200, widget=forms.Textarea(attrs={"rows": 3}))


@admin.register(Membership)
class MembershipAdmin(MembershipAdminOnly, admin.ModelAdmin):
    form = GrantForm
    list_display = ("id", "member", "plan", "starts_at", "ends_at", "status_label", "renewed_from")
    list_filter = (ExpiringMemberships, "status", "plan")

    @admin.display(description="当前资格状态")
    def status_label(self, obj):
        labels = {"current": "生效中", "future": "待生效", "expired": "已到期", "revoked": "已撤销"}
        return labels[obj.effective_status]

    search_fields = ("member__username", "member__display_name")
    list_select_related = ("member", "plan", "renewed_from")
    actions = ["renew_selected"]
    change_form_template = "admin/memberships/membership/change_form.html"

    def get_fields(self, request, obj=None):
        if obj:
            return tuple(f.name for f in Membership._meta.fields)
        return ("member", "plan", "starts_at")

    def get_readonly_fields(self, request, obj=None):
        return self.get_fields(request, obj) if obj else ()

    def get_changeform_initial_data(self, request):
        return {**super().get_changeform_initial_data(request), "starts_at": timezone.now()}

    def save_model(self, request, obj, form, change):
        if change:
            return
        saved = grant_membership(actor=request.user, member_id=obj.member_id, plan_id=obj.plan_id, starts_at=obj.starts_at)
        obj.__dict__.update(saved.__dict__)

    @admin.action(description="续期所选资格（新增一段，保留历史）")
    def renew_selected(self, request, queryset):
        for item in queryset:
            try:
                renewed = renew_membership(actor=request.user, membership_id=item.pk)
                self.message_user(request, f"资格 #{item.pk} 的续期记录为 #{renewed.pk}。")
            except BusinessError as e:
                self.message_user(request, str(e.detail), messages.ERROR)

    def response_change(self, request, obj):
        if "_revoke" in request.POST:
            form = RevokeForm(request.POST)
            if form.is_valid():
                revoke_membership(actor=request.user, membership_id=obj.pk, reason=form.cleaned_data["reason"])
                self.message_user(request, "资格已撤销；已有预约保留。")
            else:
                self.message_user(request, "请填写 1 至 200 字的撤销原因。", messages.ERROR)
        return super().response_change(request, obj)

    def change_view(self, request, object_id, form_url="", extra_context=None):
        return super().change_view(request, object_id, form_url, {**(extra_context or {}), "revoke_form": RevokeForm()})
