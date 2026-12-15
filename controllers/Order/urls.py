from django.urls import path
from .order_controller import order_cancel_view, order_create_api, order_pos_view

urlpatterns = [
    path('', order_pos_view, name='order-pos'),
    path('create/', order_create_api, name='order-create'),
    path('<int:order_id>/cancel/', order_cancel_view, name='order-cancel'),
]