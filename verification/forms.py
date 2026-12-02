from django import forms

from verification.models import Verification


class VerificationDecisionForm(forms.Form):
    """Form for Admin / Verifier to record a verification decision."""

    decision = forms.ChoiceField(
        choices=Verification.Decision.choices,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    comments = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Add review comments or correction notes...',
            }
        ),
    )
