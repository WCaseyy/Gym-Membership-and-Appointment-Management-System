from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        MEMBER = "member", "会员"
        TRAINER = "trainer", "教练"
        ADMIN = "admin", "管理员"

    display_name = models.CharField("显示名称", max_length=80, blank=True)
    role = models.CharField("角色", max_length=12, choices=Role.choices, default=Role.MEMBER)

    class Meta:
        verbose_name = "账户"
        verbose_name_plural = "账户"
        constraints = [models.CheckConstraint(condition=models.Q(role__in=["member", "trainer", "admin"]), name="valid_user_role")]

    def __str__(self):
        return self.display_name or self.username
