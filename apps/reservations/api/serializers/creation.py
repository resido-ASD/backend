from rest_framework import serializers


class CreateReservationSerializer(serializers.Serializer):
    session_id = serializers.IntegerField(min_value=1)
