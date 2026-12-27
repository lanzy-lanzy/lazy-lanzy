"""Registration for the built-in Django user model."""

from django import forms
from django.contrib.auth.forms import UserCreationForm


class RegistrationForm(UserCreationForm):
    email = forms.EmailField(
        help_text="Used for password recovery.",
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )

    class Meta(UserCreationForm.Meta):
        fields = ("username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        if self._meta.model.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Use another email address or reset your password.")
        return email
