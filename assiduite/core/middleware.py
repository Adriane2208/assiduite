from django.shortcuts import redirect
from django.urls import reverse

class AuthRedirectMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        return response

    def process_view(self, request, view_func, view_args, view_kwargs):
        # Si l'utilisateur essaie d'accéder à une page protégée sans être connecté
        if not request.user.is_authenticated and request.path != reverse('login'):
            # Rediriger vers votre page de login personnalisée
            return redirect(f'{reverse("login")}?next={request.path}')
        return None