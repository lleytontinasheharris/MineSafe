from django.shortcuts import redirect
from functools import wraps

def admin_required(view_func):
    """
    Decorator that ensures only admin users can access a view
    Non-admins are redirected to their user dashboard
    Unauthenticated users are redirected to login
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        # Check if user is logged in
        if not request.user.is_authenticated:
            return redirect('login')
        
        # Check if user is admin
        if not request.user.is_admin_user():
            return redirect('user_dashboard')
        
        # User is admin, allow access
        return view_func(request, *args, **kwargs)
    
    return _wrapped_view


def miner_required(view_func):
    """
    Decorator that ensures only authenticated users can access a view
    Unauthenticated users are redirected to login
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        # Check if user is logged in
        if not request.user.is_authenticated:
            return redirect('login')
        
        # User is authenticated, allow access
        return view_func(request, *args, **kwargs)
    
    return _wrapped_view