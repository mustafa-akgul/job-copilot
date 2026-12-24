from __future__ import annotations

from rest_framework import serializers

from applications.models import Application


class Text(serializers.CharField):
    """DRF turns 5 into "5" and trims spaces. The contract does neither."""

    def __init__(self, **kwargs) -> None:
        super().__init__(trim_whitespace=False, **kwargs)

    def to_internal_value(self, data) -> str:
        if not isinstance(data, str):
            self.fail("invalid")
        return super().to_internal_value(data)


class ApplicationCreate(serializers.Serializer):
    company = Text(max_length=200)
    role = Text(max_length=200)
    url = Text(max_length=2000, required=False, allow_null=True, allow_blank=True, default=None)
    notes = Text(max_length=2000, required=False, allow_null=True, allow_blank=True, default=None)


class ApplicationUpdate(serializers.Serializer):
    status = serializers.ChoiceField(Application.Status.choices, required=False, allow_null=True)
    notes = Text(max_length=2000, required=False, allow_null=True, allow_blank=True)


class ListQuery(serializers.Serializer):
    limit = serializers.IntegerField(required=False, default=50, min_value=0)


class ApplicationRecord(serializers.ModelSerializer):
    class Meta:
        model = Application
        fields = ["id", "company", "role", "url", "status", "filled_at", "notes"]
