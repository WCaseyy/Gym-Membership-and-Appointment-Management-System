from django import forms
from django.core.exceptions import ValidationError

from .models import Session, TrainerAvailability, TrainerQualification
from .services import validate_availability, validate_qualification, validate_session


class ValidatedAdminForm(forms.ModelForm):
    validate_write = None

    def _post_clean(self):
        super()._post_clean()
        if not self.errors:
            try:
                self.validate_write(self.instance)
            except ValidationError as error:
                if hasattr(error, "error_dict"):
                    for field, errors in error.error_dict.items():
                        self.add_error(field if field in self.fields else None, errors)
                else:
                    self.add_error(None, error)


class QualificationForm(ValidatedAdminForm):
    validate_write = staticmethod(validate_qualification)

    class Meta:
        model = TrainerQualification
        fields = ("trainer", "service", "is_active")


class AvailabilityForm(ValidatedAdminForm):
    validate_write = staticmethod(validate_availability)

    class Meta:
        model = TrainerAvailability
        fields = ("trainer", "starts_at", "ends_at", "is_active")


class SessionForm(ValidatedAdminForm):
    capacity = forms.IntegerField(label="预约容量", min_value=1)
    validate_write = staticmethod(validate_session)

    def _get_validation_exclusions(self):
        excluded = super()._get_validation_exclusions()
        # Conditional PostgreSQL exclusion constraints need the model-owned status.
        excluded.discard("status")
        return excluded

    class Meta:
        model = Session
        fields = ("service", "trainer", "room", "starts_at", "ends_at", "capacity")


class CancelSessionForm(forms.Form):
    reason = forms.CharField(label="取消原因", max_length=240, widget=forms.Textarea(attrs={"rows": 3}))
