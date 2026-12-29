from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm, PasswordResetForm, SetPasswordForm
from django.core.validators import RegexValidator
from .models import CustomUser
import re

class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email'})
    )
    full_name = forms.CharField(
        max_length=255,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Full Name'})
    )
    phone = forms.CharField(
        max_length=15,
        validators=[
            RegexValidator(
                regex=r'^\+?1?\d{9,15}$',
                message="Phone number must be entered in the format: '+999999999'. Up to 15 digits allowed."
            )
        ],
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Phone Number'})
    )
    class Meta:
        model = CustomUser
        fields = ('username', 'full_name', 'email', 'phone', 'password1', 'password2')
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Username'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password1'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Password'})
        self.fields['password2'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Confirm Password'})
    
    def clean_email(self):
        email = self.cleaned_data.get('email')
        
        # Check if email already exists
        if CustomUser.objects.filter(email=email).exists():
            raise forms.ValidationError("This email is already in use.")
        
        # Check for disposable email domains
        disposable_domains = [
            'mailinator.com', 'tempmail.com', 'temp-mail.org', 'guerrillamail.com',
            'throwawaymail.com', '10minutemail.com', 'yopmail.com', 'tempinbox.com',
            'mailnesia.com', 'mailcatch.com', 'trashmail.com', 'dispostable.com'
        ]
        
        domain = email.split('@')[-1].lower()
        if domain in disposable_domains:
            raise forms.ValidationError("Disposable email addresses are not allowed.")
        
        return email
    
    def clean_username(self):
        username = self.cleaned_data.get('username')
        
        # Check if username already exists
        if CustomUser.objects.filter(username=username).exists():
            raise forms.ValidationError("This username is already taken.")
        
        return username



class CustomAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Username'})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Password'})
    )

class CustomPasswordResetForm(PasswordResetForm):
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email'})
    )

class CustomSetPasswordForm(SetPasswordForm):
    new_password1 = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'New Password'})
    )
    new_password2 = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Confirm New Password'})
    )

class OTPVerificationForm(forms.Form):
    otp_code = forms.CharField(
        max_length=6,
        min_length=6,
        widget=forms.TextInput(attrs={
            'class': 'bg-black border border-light-green-border text-center block w-full px-4 py-2 rounded-lg text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent',
            'placeholder': 'Enter 6-digit OTP',
            'autocomplete': 'off'
        })
    )
    
    def clean_otp_code(self):
        otp = self.cleaned_data.get('otp_code')
        if not otp.isdigit() or len(otp) != 6:
            raise forms.ValidationError("OTP must be a 6-digit number.")
        return otp

class ProfileUpdateForm(forms.ModelForm):
    new_username = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
        help_text="You can change your username once every 6 months."
    )
    
    class Meta:
        model = CustomUser
        fields = [
            'full_name', 'email', 'phone', 'phone_privacy', 'profile_picture',
            'github_url', 'linkedin_url', 'twitter_url', 'website_url',
        ]
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'phone_privacy': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'profile_picture': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'github_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://github.com/username'}),
            'linkedin_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://linkedin.com/in/username'}),
            'twitter_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://x.com/username'}),
            'website_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://yoursite.com'}),
        }
        help_texts = {
            'profile_picture': "",
            'phone_privacy': "When enabled, your phone number will not be visible to other users.",
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        if self.user:
            # Check if user can change email
            if not self.user.can_change_email():
                self.fields['email'].disabled = True
                self.fields['email'].help_text = "You can only change your email twice per year."
            
            # Check if user can change phone
            if not self.user.can_change_phone():
                self.fields['phone'].disabled = True
                self.fields['phone'].help_text = "You can only change your phone number twice."
                
            # Check if user can change username
            if not self.user.can_change_username():
                self.fields['new_username'].disabled = True
                self.fields['new_username'].help_text = "You can only change your username once every 6 months."
                
    def clean_new_username(self):
        new_username = self.cleaned_data.get('new_username')
        
        # If no new username is provided, return None
        if not new_username:
            return None
            
        # Check if username already exists
        if CustomUser.objects.filter(username=new_username).exists():
            raise forms.ValidationError("This username is already taken.")
        
        return new_username

class UsernameChangeForm(forms.Form):
    new_username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'New Username'})
    )
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        if self.user and not self.user.can_change_username():
            self.fields['new_username'].disabled = True
            self.fields['new_username'].help_text = "You can only change your username once every 6 months."
    
    def clean_new_username(self):
        username = self.cleaned_data.get('new_username')
        
        # Check if username already exists
        if CustomUser.objects.filter(username=username).exists():
            raise forms.ValidationError("This username is already taken.")
        
        return username

class UserSearchForm(forms.Form):
    query = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Search by username or email'})
    )