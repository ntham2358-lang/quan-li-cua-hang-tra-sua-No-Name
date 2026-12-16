from django.urls import include, path

from controllers.Cashier.urls import urlpatterns as cashier_urlpatterns
from controllers.Manager.urls import urlpatterns as manager_urlpatterns
from controllers.Order.urls import urlpatterns as order_urlpatterns
from controllers.Owner.urls import urlpatterns as owner_urlpatterns
from .createAccount.create_account_controller import account_create_view
from .login.login_controller import (
    dashboard_view,
    login_view,
    workspace_view,
)
from .logout.logout_controller import logout_view

urlpatterns = [
    path('', dashboard_view, name='dashboard'),
    path('owner/', include(owner_urlpatterns)),
    path('manager/', include(manager_urlpatterns)),
    path('cashier/', include(cashier_urlpatterns)),
    path('order/', include(order_urlpatterns)),
    path('barista/', include('controllers.Barista.urls')),
    path('login/', login_view, name='login'),
    path('logout/', logout_view, name='logout'),
    path(
        'workspaces/<slug:role_slug>/',
        workspace_view,
        name='role-workspace',
    ),
    path(
        'accounts/create/',
        account_create_view,
        name='account-create',
    ),
]