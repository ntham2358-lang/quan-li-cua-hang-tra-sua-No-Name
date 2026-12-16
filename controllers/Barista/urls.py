from django.urls import path

from controllers.Barista.barista_controller import (
    barista_kds,
    barista_order_status,
)

urlpatterns = [
    path('', barista_kds, name='barista-kds'),
    path(
        'orders/<int:order_id>/status/',
        barista_order_status,
        name='barista-order-status',
    ),
]
