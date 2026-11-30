from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter

from .models import get_profile_for_user


class StoreAccountAdapter(DefaultAccountAdapter):
    def is_open_for_signup(self, request):
        return False


class StoreSocialAccountAdapter(DefaultSocialAccountAdapter):
    def is_open_for_signup(self, request, sociallogin):
        return True

    def save_user(self, request, sociallogin, form=None):
        user = super().save_user(request, sociallogin, form)
        get_profile_for_user(user)
        return user
