from rest_framework import serializers


class AssignServiceRequestSerializer(serializers.Serializer):
    worker_id = serializers.IntegerField(min_value=1)