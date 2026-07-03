from rest_framework import serializers


class UpdateServiceRequestStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=(
            "in_progress",
            "completed",
            "cancelled",
        ),
    )