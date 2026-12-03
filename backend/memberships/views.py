from django.utils import timezone
from rest_framework.generics import ListAPIView
from config.exceptions import BusinessError
from .models import Membership
from .serializers import MembershipSerializer


class MyMembershipList(ListAPIView):
    serializer_class = MembershipSerializer

    def get_queryset(self):
        if self.request.user.role != "member":
            raise BusinessError("member_required", "此页面仅供会员查看本人资格。", 403)
        return Membership.objects.filter(member=self.request.user).select_related("plan").prefetch_related("plan__services")

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "as_of": timezone.now()}
