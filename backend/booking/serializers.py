from collections.abc import Mapping

from rest_framework import serializers


class StrictSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            unknown = data.keys() - self.fields.keys()
            if unknown:
                raise serializers.ValidationError(
                    {name: ["Unknown field."] for name in sorted(unknown)}
                )
        return super().to_internal_value(data)


class PointInput(StrictSerializer):
    lat = serializers.DecimalField(max_digits=10, decimal_places=7, min_value=-90, max_value=90)
    lng = serializers.DecimalField(max_digits=10, decimal_places=7, min_value=-180, max_value=180)
    label = serializers.CharField(max_length=100, required=False)


class QuoteInput(StrictSerializer):
    pickup = PointInput()
    destination = PointInput()
    category_id = serializers.UUIDField()


class RideInput(StrictSerializer):
    quote_id = serializers.UUIDField()


class RealtimeTicketInput(StrictSerializer):
    ride_id = serializers.UUIDField()


class CancelInput(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=1)
    reason = serializers.ChoiceField(choices=["changed_plans", "other"])


class GPSPointInput(StrictSerializer):
    lat = serializers.DecimalField(max_digits=10, decimal_places=7, min_value=-90, max_value=90)
    lng = serializers.DecimalField(max_digits=10, decimal_places=7, min_value=-180, max_value=180)


class GPSFixInput(StrictSerializer):
    point = GPSPointInput()
    accuracy_m = serializers.DecimalField(max_digits=6, decimal_places=2, min_value=0, max_value=100)
    recorded_at = serializers.DateTimeField()


class DriverLocationInput(GPSFixInput):
    tracking_epoch = serializers.UUIDField()
    seq = serializers.IntegerField(min_value=1, max_value=9_000_000_000_000_000)


class AvailabilityInput(StrictSerializer):
    state = serializers.ChoiceField(choices=["online", "offline"])
    version = serializers.IntegerField(min_value=1)
    initial_location = GPSFixInput(required=False)

    def validate(self, attrs):
        if attrs["state"] == "offline" and "initial_location" in attrs:
            raise serializers.ValidationError({"initial_location": ["Only send location when online."]})
        return attrs


class OfferInput(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=1)


class StartRideInput(OfferInput):
    pickup_pin = serializers.RegexField(r"\A[0-9]{4}\Z", trim_whitespace=False)


class CashReportInput(StrictSerializer):
    collected = serializers.BooleanField()
    reason = serializers.ChoiceField(
        choices=["cash_not_received", "incorrect_amount", "other"], required=False,
    )

    def validate(self, attrs):
        if attrs["collected"] == ("reason" in attrs):
            raise serializers.ValidationError(
                {"reason": ["Provide a reason only when cash was not collected."]}
            )
        return attrs


class EarningsPeriodInput(serializers.Serializer):
    from_date = serializers.DateField(required=False)
    to_date = serializers.DateField(required=False)
