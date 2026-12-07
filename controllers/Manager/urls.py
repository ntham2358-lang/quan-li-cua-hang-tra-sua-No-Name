from django.urls import path

from controllers.Manager import manager_controller

urlpatterns = [
    path('', manager_controller.manager_dashboard, name='manager-dashboard'),
    path('staff/', manager_controller.manager_staff, name='manager-staff'),
    path('shifts/', manager_controller.manager_shifts, name='manager-shifts'),
    path(
        'inventory/',
        manager_controller.manager_inventory,
        name='manager-inventory',
    ),
    path(
        'recipes/',
        manager_controller.manager_recipes,
        name='manager-recipes',
    ),
    path(
        'reports/',
        manager_controller.manager_reports,
        name='manager-reports',
    ),
    path(
        'approvals/',
        manager_controller.manager_approvals,
        name='manager-approvals',
    ),
]
