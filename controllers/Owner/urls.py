from django.urls import path

from controllers.Owner import owner_controller

urlpatterns = [
    path('', owner_controller.owner_dashboard, name='owner-dashboard'),
    path('reports/', owner_controller.owner_revenue_report, name='owner-reports'),
    path('approvals/', owner_controller.owner_approvals, name='owner-approvals'),
    path(
        'decisions/',
        owner_controller.owner_decision_history,
        name='owner-decision-history',
    ),
]
