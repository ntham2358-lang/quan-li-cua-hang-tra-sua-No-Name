from django.urls import path

from controllers.Cashier import cashier_controller

urlpatterns = [
    path('', cashier_controller.cashier_pos, name='cashier-pos'),
    path('history/', cashier_controller.cashier_history, name='cashier-history'),
    path(
        'orders/<int:order_id>/promotion/apply/',
        cashier_controller.cashier_apply_promotion,
        name='cashier-apply-promotion',
    ),
    path(
        'orders/<int:order_id>/promotion/remove/',
        cashier_controller.cashier_remove_promotion,
        name='cashier-remove-promotion',
    ),
    path(
        'orders/<int:order_id>/customer/attach/',
        cashier_controller.cashier_attach_customer,
        name='cashier-attach-customer',
    ),
    path(
        'orders/<int:order_id>/customer/detach/',
        cashier_controller.cashier_detach_customer,
        name='cashier-detach-customer',
    ),
    path(
        'orders/<int:order_id>/pay/',
        cashier_controller.cashier_complete_payment,
        name='cashier-complete-payment',
    ),
    path(
        'orders/<int:order_id>/cancel/',
        cashier_controller.cashier_cancel_order,
        name='cashier-cancel-order',
    ),
    path(
        'orders/<int:order_id>/receipt/',
        cashier_controller.cashier_receipt,
        name='cashier-receipt',
    ),
]
