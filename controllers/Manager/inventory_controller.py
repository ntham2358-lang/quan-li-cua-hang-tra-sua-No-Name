from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from controllers.Manager.inventory_forms import (
    DrinkRecipeForm,
    IngredientFilterForm,
    IngredientForm,
    StockMovementFilterForm,
    StockVoucherCreateForm,
    StockVoucherDetailForm,
    StockVoucherFilterForm,
    ToppingRecipeForm,
)
from controllers.Manager.manager_decorators import manager_required
from models.Manager.inventory_model import (
    InventoryNotFoundError,
    InventoryValidationError,
    cancel_stock_voucher,
    create_ingredient,
    create_stock_voucher,
    delete_voucher_detail,
    get_ingredient,
    get_stock_voucher,
    inventory_summary,
    list_ingredients,
    list_stock_movements,
    list_stock_vouchers,
    list_voucher_details,
    post_stock_voucher,
    set_ingredient_active,
    update_ingredient,
    upsert_voucher_detail,
)
from models.Manager.menu_model import (
    list_products,
    list_sizes,
    list_toppings,
)
from models.Manager.recipe_model import (
    RecipeNotFoundError,
    RecipeValidationError,
    delete_recipe,
    list_drink_recipes,
    list_missing_drink_recipes,
    list_missing_topping_recipes,
    list_topping_recipes,
    upsert_drink_recipe,
    upsert_topping_recipe,
)


def _format_qty(value):
    if value is None:
        return '0'
    text = f'{value:.3f}'.rstrip('0').rstrip('.')
    return text or '0'


# ---------------------------------------------------------------------------
# Nguyên liệu & tồn kho
# ---------------------------------------------------------------------------

@manager_required
def manager_inventory(request):
    filter_form = IngredientFilterForm(request.GET or None)
    keyword = None
    only_low_stock = False
    if filter_form.is_valid():
        keyword = (filter_form.cleaned_data.get('keyword') or '').strip() or None
        only_low_stock = filter_form.cleaned_data.get('stock_state') == 'low'

    ingredients = list_ingredients(keyword=keyword, only_low_stock=only_low_stock)
    for item in ingredients:
        item['stock_label'] = _format_qty(item['stock_quantity'])
        item['threshold_label'] = _format_qty(item['min_threshold'])

    summary = inventory_summary()
    return render(
        request,
        'Manager/inventory_list.html',
        {
            'account': request.staff_account,
            'active_section': 'inventory',
            'filter_form': filter_form,
            'ingredients': ingredients,
            'summary': summary,
        },
    )


@manager_required
def manager_ingredient_create(request):
    form = IngredientForm(request.POST or None, is_edit=False)
    if request.method == 'POST' and form.is_valid():
        try:
            create_ingredient(form.cleaned_data)
        except InventoryValidationError as error:
            form.add_error(error.field_name, error.message)
        else:
            messages.success(request, 'Đã thêm nguyên liệu mới.')
            return redirect('manager-inventory')

    return render(
        request,
        'Manager/ingredient_form.html',
        {
            'account': request.staff_account,
            'active_section': 'inventory',
            'form': form,
            'page_title': 'Thêm nguyên liệu',
            'submit_label': 'Lưu nguyên liệu',
        },
    )


@manager_required
def manager_ingredient_edit(request, ingredient_id):
    try:
        ingredient = get_ingredient(ingredient_id)
    except InventoryNotFoundError:
        messages.error(request, 'Không tìm thấy nguyên liệu.')
        return redirect('manager-inventory')

    form = IngredientForm(
        request.POST or None,
        is_edit=True,
        initial={
            'ingredient_name': ingredient['ingredient_name'],
            'unit': ingredient['unit'],
            'stock_quantity': ingredient['stock_quantity'],
            'min_threshold': ingredient['min_threshold'],
            'is_active': ingredient['is_active'],
        },
    )
    if request.method == 'POST' and form.is_valid():
        try:
            update_ingredient(ingredient_id, form.cleaned_data)
        except InventoryValidationError as error:
            form.add_error(error.field_name, error.message)
        else:
            messages.success(request, 'Đã cập nhật thông tin nguyên liệu.')
            return redirect('manager-inventory')

    return render(
        request,
        'Manager/ingredient_form.html',
        {
            'account': request.staff_account,
            'active_section': 'inventory',
            'form': form,
            'page_title': f"Sửa nguyên liệu: {ingredient['ingredient_name']}",
            'submit_label': 'Cập nhật nguyên liệu',
        },
    )


@manager_required
@require_POST
def manager_ingredient_toggle(request, ingredient_id):
    try:
        ingredient = get_ingredient(ingredient_id)
        set_ingredient_active(ingredient_id, not ingredient['is_active'])
        state = 'kích hoạt' if not ingredient['is_active'] else 'ngừng dùng'
        messages.success(
            request, f'Đã {state} nguyên liệu "{ingredient["ingredient_name"]}".'
        )
    except InventoryNotFoundError:
        messages.error(request, 'Không tìm thấy nguyên liệu.')
    return redirect('manager-inventory')


# ---------------------------------------------------------------------------
# Công thức định lượng (recipes)
# ---------------------------------------------------------------------------

def _safe_int(raw):
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


@manager_required
def manager_recipes(request):
    mode = request.GET.get('mode', 'drink')
    if mode not in ('drink', 'topping'):
        mode = 'drink'

    products = list_products()
    sizes = list_sizes(active_only=True)
    toppings = list_toppings()
    ingredients = list_ingredients(active_only=True)

    selected_product_id = _safe_int(request.GET.get('product_id'))
    selected_size_id = _safe_int(request.GET.get('size_id'))
    selected_topping_id = _safe_int(request.GET.get('topping_id'))

    if mode == 'drink':
        if selected_product_id is None and products:
            selected_product_id = products[0]['product_id']
        if selected_size_id is None and sizes:
            selected_size_id = sizes[0]['size_id']
        recipe_rows = (
            list_drink_recipes(selected_product_id, selected_size_id)
            if selected_product_id and selected_size_id
            else []
        )
    else:
        if selected_topping_id is None and toppings:
            selected_topping_id = toppings[0]['topping_id']
        recipe_rows = (
            list_topping_recipes(selected_topping_id)
            if selected_topping_id
            else []
        )

    for row in recipe_rows:
        row['qty_label'] = _format_qty(row['quantity_required'])
        row['stock_label'] = _format_qty(row['stock_quantity'])

    missing_drinks = list_missing_drink_recipes()
    missing_toppings = list_missing_topping_recipes()
    missing_total = len(missing_drinks) + len(missing_toppings)

    # Khai báo biến has_selection ngay trước return render(...)
    has_selection = (
        (mode == 'drink' and bool(selected_product_id) and bool(selected_size_id))
        or (mode == 'topping' and bool(selected_topping_id))
    )

    return render(
        request,
        'Manager/recipe_list.html',
        {
            'account': request.staff_account,
            'active_section': 'recipes',
            'mode': mode,
            'products': products,
            'sizes': sizes,
            'toppings': toppings,
            'ingredients': ingredients,
            'selected_product_id': selected_product_id,
            'selected_size_id': selected_size_id,
            'selected_topping_id': selected_topping_id,
            'recipe_rows': recipe_rows,
            'missing_drinks': missing_drinks,
            'missing_toppings': missing_toppings,
            'missing_total': missing_total,
            'has_selection': has_selection,
        },
    )


@manager_required
@require_POST
def manager_recipe_save_drink(request):
    form = DrinkRecipeForm(request.POST)
    product_id = request.POST.get('product_id', '')
    size_id = request.POST.get('size_id', '')
    if form.is_valid():
        try:
            upsert_drink_recipe(
                form.cleaned_data['product_id'],
                form.cleaned_data['size_id'],
                form.cleaned_data['ingredient_id'],
                form.cleaned_data['quantity_required'],
            )
            messages.success(request, 'Đã lưu định lượng cho món.')
        except RecipeValidationError as error:
            messages.error(request, error.message)
    else:
        messages.error(request, 'Định lượng nguyên liệu phải lớn hơn 0.')
    return redirect(f'/manager/recipes/?mode=drink&product_id={product_id}&size_id={size_id}')


@manager_required
@require_POST
def manager_recipe_save_topping(request):
    form = ToppingRecipeForm(request.POST)
    topping_id = request.POST.get('topping_id', '')
    if form.is_valid():
        try:
            upsert_topping_recipe(
                form.cleaned_data['topping_id'],
                form.cleaned_data['ingredient_id'],
                form.cleaned_data['quantity_required'],
            )
            messages.success(request, 'Đã lưu định lượng cho topping.')
        except RecipeValidationError as error:
            messages.error(request, error.message)
    else:
        messages.error(request, 'Định lượng nguyên liệu phải lớn hơn 0.')
    return redirect(f'/manager/recipes/?mode=topping&topping_id={topping_id}')


@manager_required
@require_POST
def manager_recipe_delete(request, recipe_id):
    next_query = request.POST.get('next_query', '')
    try:
        delete_recipe(recipe_id)
        messages.success(request, 'Đã xóa dòng công thức.')
    except RecipeNotFoundError:
        messages.error(request, 'Không tìm thấy dòng công thức.')
    return redirect(f'/manager/recipes/{next_query}')

# ---------------------------------------------------------------------------
# Phiếu nhập / xuất hủy kho & Lịch sử biến động kho
# ---------------------------------------------------------------------------

def _format_vnd(value):
    return f'{int(value or 0):,}'.replace(',', '.') + ' ₫'


@manager_required
def manager_stock_vouchers(request):
    filter_form = StockVoucherFilterForm(request.GET or None)
    voucher_type = None
    status = None
    if filter_form.is_valid():
        voucher_type = filter_form.cleaned_data.get('voucher_type') or None
        status = filter_form.cleaned_data.get('status') or None

    vouchers = list_stock_vouchers(voucher_type=voucher_type, status=status)
    for row in vouchers:
        row['total_cost_formatted'] = _format_vnd(row['total_cost'])
        row['type_label'] = 'Nhập kho' if row['voucher_type'] == 'IMPORT' else 'Xuất hủy'

    return render(
        request,
        'Manager/stock_voucher_list.html',
        {
            'account': request.staff_account,
            'active_section': 'inventory',
            'filter_form': filter_form,
            'create_form': StockVoucherCreateForm(),
            'vouchers': vouchers,
        },
    )


@manager_required
@require_POST
def manager_stock_voucher_create(request):
    form = StockVoucherCreateForm(request.POST)
    if form.is_valid():
        import_id = create_stock_voucher(
            staff_id=request.staff_account['staff_id'],
            voucher_type=form.cleaned_data['voucher_type'],
            note=(form.cleaned_data.get('note') or '').strip(),
        )
        messages.success(request, f'Đã tạo phiếu nháp #{import_id}. Hãy thêm nguyên liệu rồi chốt phiếu.')
        return redirect('manager-stock-voucher-detail', import_id=import_id)
    messages.error(request, 'Thông tin tạo phiếu kho không hợp lệ.')
    return redirect('manager-stock-vouchers')


@manager_required
def manager_stock_voucher_detail(request, import_id):
    try:
        voucher = get_stock_voucher(import_id)
    except InventoryNotFoundError:
        messages.error(request, 'Không tìm thấy phiếu kho.')
        return redirect('manager-stock-vouchers')

    details = list_voucher_details(import_id)
    for item in details:
        item['qty_label'] = _format_qty(item['quantity'])
        item['stock_label'] = _format_qty(item['stock_quantity'])
        item['unit_price_formatted'] = _format_vnd(item['unit_price'])
        item['line_cost_formatted'] = _format_vnd(item['line_cost'])

    voucher['total_cost_formatted'] = _format_vnd(voucher['total_cost'])
    voucher['type_label'] = 'Phiếu nhập kho' if voucher['voucher_type'] == 'IMPORT' else 'Phiếu xuất hủy'
    is_draft = voucher['status'] == 'Nháp'
    ingredients = list_ingredients(active_only=True) if is_draft else []

    return render(
        request,
        'Manager/stock_voucher_detail.html',
        {
            'account': request.staff_account,
            'active_section': 'inventory',
            'voucher': voucher,
            'details': details,
            'is_draft': is_draft,
            'ingredients': ingredients,
        },
    )


@manager_required
@require_POST
def manager_stock_voucher_item_save(request, import_id):
    form = StockVoucherDetailForm(request.POST)
    if form.is_valid():
        try:
            upsert_voucher_detail(
                import_id=import_id,
                ingredient_id=form.cleaned_data['ingredient_id'],
                quantity=form.cleaned_data['quantity'],
                unit_price=form.cleaned_data['unit_price'],
            )
            messages.success(request, 'Đã lưu dòng nguyên liệu vào phiếu.')
        except InventoryNotFoundError:
            messages.error(request, 'Không tìm thấy phiếu kho.')
            return redirect('manager-stock-vouchers')
        except InventoryValidationError as error:
            messages.error(request, error.message)
    else:
        messages.error(request, 'Số lượng phải lớn hơn 0 và đơn giá không được âm.')
    return redirect('manager-stock-voucher-detail', import_id=import_id)


@manager_required
@require_POST
def manager_stock_voucher_item_delete(request, import_id, detail_id):
    try:
        delete_voucher_detail(import_id, detail_id)
        messages.success(request, 'Đã xóa dòng nguyên liệu khỏi phiếu.')
    except InventoryNotFoundError:
        messages.error(request, 'Không tìm thấy dòng chi tiết.')
    except InventoryValidationError as error:
        messages.error(request, error.message)
    return redirect('manager-stock-voucher-detail', import_id=import_id)


@manager_required
@require_POST
def manager_stock_voucher_post(request, import_id):
    try:
        post_stock_voucher(import_id)
        messages.success(
            request,
            f'Đã chốt phiếu #{import_id}. Tồn kho và sổ biến động đã được cập nhật tự động.',
        )
    except InventoryValidationError as error:
        messages.error(request, error.message)
    return redirect('manager-stock-voucher-detail', import_id=import_id)


@manager_required
@require_POST
def manager_stock_voucher_cancel(request, import_id):
    try:
        cancel_stock_voucher(import_id)
        messages.success(request, f'Đã hủy phiếu nháp #{import_id}.')
    except InventoryValidationError as error:
        messages.error(request, error.message)
    return redirect('manager-stock-voucher-detail', import_id=import_id)


@manager_required
def manager_stock_movements(request):
    filter_form = StockMovementFilterForm(request.GET or None)
    ingredient_id = None
    movement_type = None
    if filter_form.is_valid():
        ingredient_id = filter_form.cleaned_data.get('ingredient_id')
        movement_type = filter_form.cleaned_data.get('movement_type') or None

    movements = list_stock_movements(
        ingredient_id=ingredient_id,
        movement_type=movement_type,
    )
    type_labels = {
        'IMPORT': 'Nhập kho',
        'WASTE': 'Xuất hủy',
        'SALE': 'Bán hàng',
        'ADJUSTMENT': 'Điều chỉnh',
    }
    for row in movements:
        qty = row['quantity_change']
        prefix = '+' if qty > 0 else ''
        row['qty_change_label'] = f'{prefix}{_format_qty(qty)}'
        row['is_positive'] = qty > 0
        row['type_label'] = type_labels.get(row['movement_type'], row['movement_type'])

    return render(
        request,
        'Manager/stock_movement_list.html',
        {
            'account': request.staff_account,
            'active_section': 'inventory',
            'filter_form': filter_form,
            'ingredients': list_ingredients(),
            'movements': movements,
        },
    )