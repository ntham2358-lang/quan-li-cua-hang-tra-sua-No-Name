from django.contrib import messages
from django.shortcuts import redirect
from django.views.decorators.http import require_POST


@require_POST
def logout_view(request):
    request.session.flush()
    messages.success(request, 'Bạn đã đăng xuất.')
    return redirect('login')
