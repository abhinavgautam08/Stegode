from django.contrib.auth.decorators import user_passes_test

def admin_required(view_func):
    """
    Decorator for views that checks that the user is logged in and is a staff
    member.
    """
    decorated_view_func = user_passes_test(
        lambda u: u.is_authenticated and u.is_staff,
        login_url='blog:home'
    )(view_func)
    return decorated_view_func
