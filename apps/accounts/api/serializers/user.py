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


class ProfileBuildingSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)


class ProfileUnitSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    unit_number = serializers.CharField(read_only=True)


class ProfileManagerSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(read_only=True)
    first_name = serializers.CharField(read_only=True)
    last_name = serializers.CharField(read_only=True)


class ActiveResidencySerializer(serializers.Serializer):
    building = ProfileBuildingSerializer(
        source="unit.building",
        read_only=True,
    )
    unit = ProfileUnitSerializer(read_only=True)
    manager = ProfileManagerSerializer(
        source="unit.building.manager",
        read_only=True,
    )
    is_primary = serializers.BooleanField(read_only=True)
    moved_in_at = serializers.DateField(read_only=True, allow_null=True)


class ManagedBuildingSerializer(ProfileBuildingSerializer):
    status = serializers.CharField(read_only=True)


class CurrentUserSerializer(UserSummarySerializer):
    active_residency = ActiveResidencySerializer(
        source="current_active_residency",
        read_only=True,
        allow_null=True,
    )
    managed_buildings = ManagedBuildingSerializer(
        source="current_managed_buildings",
        many=True,
        read_only=True,
    )
