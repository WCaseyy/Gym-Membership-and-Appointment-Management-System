from django.urls import path
from .views import MyMembershipList

urlpatterns = [path("", MyMembershipList.as_view(), name="my-memberships")]
