"""Forms for the [[ project_title ]] portfolio."""

from __future__ import annotations

from django import forms

from apps.portfolio.models import ContactMessage


class ContactForm(forms.ModelForm):
    """Contact form with a hidden honeypot field to block automated spam."""

    website = forms.CharField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = ContactMessage
        fields = ["name", "email", "subject", "message"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Your name", "autocomplete": "name"}),
            "email": forms.EmailInput(
                attrs={"placeholder": "you@company.com", "autocomplete": "email"}
            ),
            "subject": forms.TextInput(attrs={"placeholder": "Project inquiry, role, or hello"}),
            "message": forms.Textarea(
                attrs={
                    "rows": 5,
                    "placeholder": "Tell me about your project, timeline, or goals...",
                }
            ),
        }

    def clean_website(self) -> str:
        value = (self.cleaned_data.get("website") or "").strip()
        if value:
            raise forms.ValidationError("Spam submission rejected.")
        return value

    def clean_name(self) -> str:
        value = (self.cleaned_data.get("name") or "").strip()
        if len(value) < 2:
            raise forms.ValidationError("Please enter your name.")
        return value

    def clean_message(self) -> str:
        value = (self.cleaned_data.get("message") or "").strip()
        if len(value) < 10:
            raise forms.ValidationError("Please include at least a brief message (10+ characters).")
        return value
