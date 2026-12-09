from django.urls import path

from controllers.Manager import (
    crm_promo_controller,
    inventory_controller,
    manager_controller,
    menu_controller,
    report_approval_controller,
)

urlpatterns = [
    path('', manager_controller.manager_dashboard, name='manager-dashboard'),

    # ----- Nhân viên -----
    path('staff/', manager_controller.manager_staff, name='manager-staff'),
    path('staff/new/', manager_controller.manager_staff_create, name='manager-staff-create'),
    path('staff/<int:staff_id>/edit/', manager_controller.manager_staff_edit, name='manager-staff-edit'),

    # ----- Ca làm -----
    path('shifts/', manager_controller.manager_shifts, name='manager-shifts'),
    path('shifts/new/', manager_controller.manager_shift_create, name='manager-shift-create'),
    path('shifts/<int:shift_id>/edit/', manager_controller.manager_shift_edit, name='manager-shift-edit'),
    path('shifts/<int:shift_id>/toggle/', manager_controller.manager_shift_toggle, name='manager-shift-toggle'),

    # ----- Chấm công -----
    path('attendances/', manager_controller.manager_attendances, name='manager-attendances'),
    path('attendances/assign/', manager_controller.manager_attendance_assign, name='manager-attendance-assign'),
    path('attendances/<int:attendance_id>/check-in/', manager_controller.manager_attendance_check_in, name='manager-attendance-check-in'),
    path('attendances/<int:attendance_id>/check-out/', manager_controller.manager_attendance_check_out, name='manager-attendance-check-out'),
    path('attendances/<int:attendance_id>/delete/', manager_controller.manager_attendance_delete, name='manager-attendance-delete'),

    # ----- Thực đơn (Chặng 1) -----
    path('menu/', menu_controller.manager_menu, name='manager-menu'),
    path('menu/products/new/', menu_controller.manager_product_create, name='manager-product-create'),
    path('menu/products/<int:product_id>/edit/', menu_controller.manager_product_edit, name='manager-product-edit'),
    path('menu/categories/new/', menu_controller.manager_category_create, name='manager-category-create'),
    path('menu/categories/<int:category_id>/toggle/', menu_controller.manager_category_toggle, name='manager-category-toggle'),
    path('menu/sizes/new/', menu_controller.manager_size_create, name='manager-size-create'),
    path('menu/sizes/<int:size_id>/edit/', menu_controller.manager_size_edit, name='manager-size-edit'),
    path('menu/toppings/new/', menu_controller.manager_topping_create, name='manager-topping-create'),
    path('menu/toppings/<int:topping_id>/edit/', menu_controller.manager_topping_edit, name='manager-topping-edit'),

    # ----- Kho & Công thức (Chặng 1 & 2) -----
    path('inventory/', inventory_controller.manager_inventory, name='manager-inventory'),
    path('inventory/new/', inventory_controller.manager_ingredient_create, name='manager-ingredient-create'),
    path('inventory/<int:ingredient_id>/edit/', inventory_controller.manager_ingredient_edit, name='manager-ingredient-edit'),
    path('inventory/<int:ingredient_id>/toggle/', inventory_controller.manager_ingredient_toggle, name='manager-ingredient-toggle'),
    path('inventory/vouchers/', inventory_controller.manager_stock_vouchers, name='manager-stock-vouchers'),
    path('inventory/vouchers/new/', inventory_controller.manager_stock_voucher_create, name='manager-stock-voucher-create'),
    path('inventory/vouchers/<int:import_id>/', inventory_controller.manager_stock_voucher_detail, name='manager-stock-voucher-detail'),
    path('inventory/vouchers/<int:import_id>/items/save/', inventory_controller.manager_stock_voucher_item_save, name='manager-stock-voucher-item-save'),
    path('inventory/vouchers/<int:import_id>/items/<int:detail_id>/delete/', inventory_controller.manager_stock_voucher_item_delete, name='manager-stock-voucher-item-delete'),
    path('inventory/vouchers/<int:import_id>/post/', inventory_controller.manager_stock_voucher_post, name='manager-stock-voucher-post'),
    path('inventory/vouchers/<int:import_id>/cancel/', inventory_controller.manager_stock_voucher_cancel, name='manager-stock-voucher-cancel'),
    path('inventory/movements/', inventory_controller.manager_stock_movements, name='manager-stock-movements'),
    path('recipes/', inventory_controller.manager_recipes, name='manager-recipes'),
    path('recipes/drink/save/', inventory_controller.manager_recipe_save_drink, name='manager-recipe-save-drink'),
    path('recipes/topping/save/', inventory_controller.manager_recipe_save_topping, name='manager-recipe-save-topping'),
    path('recipes/<int:recipe_id>/delete/', inventory_controller.manager_recipe_delete, name='manager-recipe-delete'),

    # ----- Báo cáo & Gửi yêu cầu phê duyệt (Chặng 3) -----
    path('reports/', report_approval_controller.manager_reports, name='manager-reports'),
    path('approvals/', report_approval_controller.manager_approvals, name='manager-approvals'),
    path('approvals/new/', report_approval_controller.manager_approval_create, name='manager-approval-create'),
    # ----- Khách hàng & Khuyến mãi (Chặng 4) -----
    path('customers/', crm_promo_controller.manager_customers, name='manager-customers'),
    path('customers/new/', crm_promo_controller.manager_customer_create, name='manager-customer-create'),
    path('customers/<int:customer_id>/', crm_promo_controller.manager_customer_detail, name='manager-customer-detail'),
    path('customers/<int:customer_id>/edit/', crm_promo_controller.manager_customer_edit, name='manager-customer-edit'),
    path('customers/<int:customer_id>/points/', crm_promo_controller.manager_customer_adjust_points, name='manager-customer-adjust-points'),
    path('promotions/', crm_promo_controller.manager_promotions, name='manager-promotions'),
    path('promotions/new/', crm_promo_controller.manager_promotion_create, name='manager-promotion-create'),
    path('promotions/<int:promotion_id>/edit/', crm_promo_controller.manager_promotion_edit, name='manager-promotion-edit'),
    path('promotions/<int:promotion_id>/toggle/', crm_promo_controller.manager_promotion_toggle, name='manager-promotion-toggle'),
]