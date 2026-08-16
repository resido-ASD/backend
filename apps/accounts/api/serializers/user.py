from rest_framework import serializers

from apps.accounts.models import User


class UserSummarySerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    first_name = serializers.CharField(read_only=True)
    last_name = serializers.CharField(read_only=True)
    email = serializers.EmailField(read_only=True)
    username = serializers.CharField(read_only=True)
    role = serializers.CharField(read_only=True)
    manager_approval_status = serializers.ChoiceField(
        choices=User.ManagerApprovalStatus.choices,
        read_only=True,
        allow_null=True,
    )
