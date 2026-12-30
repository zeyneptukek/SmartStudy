from django.utils import translation


class ProfileLanguageMiddleware:
    """Use the language saved in the logged-in student's profile (set from the language switcher).

    Must come after AuthenticationMiddleware and LocaleMiddleware in settings.MIDDLEWARE.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            profile = getattr(request.user, 'profile', None)
            if profile and profile.language:
                translation.activate(profile.language)
                request.LANGUAGE_CODE = profile.language
        return self.get_response(request)
