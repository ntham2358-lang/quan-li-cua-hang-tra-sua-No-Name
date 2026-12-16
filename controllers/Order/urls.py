from django.urls import path
from .order_controller import (
    order_cancel_view,
    order_create_api,
    order_pos_view,
    order_ready_notifications_api,
)

urlpatterns = [
    path('', order_pos_view, name='order-pos'),
    path('create/', order_create_api, name='order-create'),
    path('api/ready-orders/', order_ready_notifications_api, name='order-ready-api'),
    path('<int:order_id>/cancel/', order_cancel_view, name='order-cancel'),
]