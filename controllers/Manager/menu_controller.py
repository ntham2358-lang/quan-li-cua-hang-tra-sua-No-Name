from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from controllers.Manager.manager_decorators import manager_required
from controllers.Manager.menu_forms import (
    CategoryForm,
    ProductFilterForm,
    ProductForm,
    SizeForm,
    ToppingForm,
)
from models.Manager.menu_model import (
    MenuNotFoundError,
    MenuValidationError,
    create_category,
    create_product,
    create_size,
    create_topping,
    get_category,
    get_product,
    get_size,
    get_topping,
    list_categories,
    list_products,
    list_sizes,
    list_toppings,
    set_category_active,
    update_product,
    update_size,
    update_topping,
)


def _format_vnd(value):
    return f'{int(value or 0):,}'.replace(',', '.') + ' ₫'


@manager_required
def manager_menu(request):
    tab = request.GET.get('tab', 'products')
    if tab not in ('products', 'categories', 'sizes', 'toppings'):
        tab = 'products'

    filter_form = ProductFilterForm(request.GET or None)
    category_id = None
    status = None
    keyword = None
    if filter_form.is_valid():
        category_id = filter_form.cleaned_data.get('category_id')
        status = filter_form.cleaned_data.get('status') or None
        keyword = (filter_form.cleaned_data.get('keyword') or '').strip() or None

    categories = list_categories()
    products = list_products(category_id=category_id, status=status, keyword=keyword)
    for item in products:
        item['price_formatted'] = _format_vnd(item['base_price'])

    sizes = list_sizes()
    for item in sizes:
        item['extra_price_formatted'] = _format_vnd(item['extra_price'])

    toppings = list_toppings()
    for item in toppings:
        item['price_formatted'] = _format_vnd(item['price'])

    return render(
        request,
        'Manager/menu_list.html',
        {
            'account': request.staff_account,
            'active_section': 'menu',
            'active_tab': tab,
            'filter_form': filter_form,
            'category_form': CategoryForm(),
            'categories': categories,
            'products': products,
            'sizes': sizes,
            'toppings': toppings,
        },
    )


@manager_required
def manager_product_create(request):
    categories = list_categories(active_only=True)
    form = ProductForm(request.POST or None, categories=categories)
    if request.method == 'POST' and form.is_valid():
        try:
            create_product(form.cleaned_data)
        except MenuValidationError as error:
            form.add_error(
                None if error.field_name == '__all__' else error.field_name,
                error.message,
            )
        else:
            messages.success(request, 'Đã thêm sản phẩm mới vào thực đơn.')
            return redirect('/manager/menu/?tab=products')

    return render(
        request,
        'Manager/menu_form.html',
        {
            'account': request.staff_account,
            'active_section': 'menu',
            'form': form,
            'page_title': 'Thêm sản phẩm',
            'page_eyebrow': 'THỰC ĐƠN · SẢN PHẨM',
            'submit_label': 'Lưu sản phẩm',
            'cancel_url': '/manager/menu/?tab=products',
        },
    )


@manager_required
def manager_product_edit(request, product_id):
    try:
        product = get_product(product_id)
    except MenuNotFoundError:
        messages.error(request, 'Không tìm thấy sản phẩm.')
        return redirect('/manager/menu/?tab=products')

    categories = list_categories()
    initial = {
        'category_id': str(product['category_id']),
        'product_name': product['product_name'],
        'base_price': int(product['base_price']),
        'status': product['status'],
        'image_url': product['image_url'] or '',
        'description': product['description'] or '',
    }
    form = ProductForm(
        request.POST or None,
        initial=initial,
        categories=categories,
    )
    if request.method == 'POST' and form.is_valid():
        try:
            update_product(product_id, form.cleaned_data)
        except MenuValidationError as error:
            form.add_error(
                None if error.field_name == '__all__' else error.field_name,
                error.message,
            )
        else:
            messages.success(request, 'Đã cập nhật sản phẩm.')
            return redirect('/manager/menu/?tab=products')

    return render(
        request,
        'Manager/menu_form.html',
        {
            'account': request.staff_account,
            'active_section': 'menu',
            'form': form,
            'page_title': f"Sửa sản phẩm: {product['product_name']}",
            'page_eyebrow': 'THỰC ĐƠN · SẢN PHẨM',
            'submit_label': 'Cập nhật sản phẩm',
            'cancel_url': '/manager/menu/?tab=products',
        },
    )


@manager_required
@require_POST
def manager_category_create(request):
    form = CategoryForm(request.POST)
    if form.is_valid():
        try:
            create_category(form.cleaned_data)
            messages.success(request, 'Đã thêm danh mục mới.')
        except MenuValidationError as error:
            messages.error(request, error.message)
    else:
        messages.error(request, 'Tên danh mục không hợp lệ.')
    return redirect('/manager/menu/?tab=categories')


@manager_required
@require_POST
def manager_category_toggle(request, category_id):
    try:
        category = get_category(category_id)
        set_category_active(category_id, not category['is_active'])
        state = 'bật' if not category['is_active'] else 'tắt'
        messages.success(request, f'Đã {state} danh mục "{category["category_name"]}".')
    except MenuNotFoundError:
        messages.error(request, 'Không tìm thấy danh mục.')
    return redirect('/manager/menu/?tab=categories')


@manager_required
def manager_size_create(request):
    form = SizeForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            create_size(form.cleaned_data)
        except MenuValidationError as error:
            form.add_error(error.field_name, error.message)
        else:
            messages.success(request, 'Đã thêm size mới.')
            return redirect('/manager/menu/?tab=sizes')

    return render(
        request,
        'Manager/menu_form.html',
        {
            'account': request.staff_account,
            'active_section': 'menu',
            'form': form,
            'page_title': 'Thêm size đồ uống',
            'page_eyebrow': 'THỰC ĐƠN · SIZE',
            'submit_label': 'Lưu size',
            'cancel_url': '/manager/menu/?tab=sizes',
        },
    )


@manager_required
def manager_size_edit(request, size_id):
    try:
        size = get_size(size_id)
    except MenuNotFoundError:
        messages.error(request, 'Không tìm thấy size.')
        return redirect('/manager/menu/?tab=sizes')

    form = SizeForm(
        request.POST or None,
        initial={
            'size_name': size['size_name'],
            'extra_price': int(size['extra_price']),
            'is_active': size['is_active'],
        },
    )
    if request.method == 'POST' and form.is_valid():
        try:
            update_size(size_id, form.cleaned_data)
        except MenuValidationError as error:
            form.add_error(error.field_name, error.message)
        else:
            messages.success(request, 'Đã cập nhật size.')
            return redirect('/manager/menu/?tab=sizes')

    return render(
        request,
        'Manager/menu_form.html',
        {
            'account': request.staff_account,
            'active_section': 'menu',
            'form': form,
            'page_title': f"Sửa size {size['size_name']}",
            'page_eyebrow': 'THỰC ĐƠN · SIZE',
            'submit_label': 'Cập nhật size',
            'cancel_url': '/manager/menu/?tab=sizes',
        },
    )


@manager_required
def manager_topping_create(request):
    form = ToppingForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            create_topping(form.cleaned_data)
        except MenuValidationError as error:
            form.add_error(error.field_name, error.message)
        else:
            messages.success(request, 'Đã thêm topping mới.')
            return redirect('/manager/menu/?tab=toppings')

    return render(
        request,
        'Manager/menu_form.html',
        {
            'account': request.staff_account,
            'active_section': 'menu',
            'form': form,
            'page_title': 'Thêm topping',
            'page_eyebrow': 'THỰC ĐƠN · TOPPING',
            'submit_label': 'Lưu topping',
            'cancel_url': '/manager/menu/?tab=toppings',
        },
    )


@manager_required
def manager_topping_edit(request, topping_id):
    try:
        topping = get_topping(topping_id)
    except MenuNotFoundError:
        messages.error(request, 'Không tìm thấy topping.')
        return redirect('/manager/menu/?tab=toppings')

    form = ToppingForm(
        request.POST or None,
        initial={
            'topping_name': topping['topping_name'],
            'price': int(topping['price']),
            'status': topping['status'],
        },
    )
    if request.method == 'POST' and form.is_valid():
        try:
            update_topping(topping_id, form.cleaned_data)
        except MenuValidationError as error:
            form.add_error(error.field_name, error.message)
        else:
            messages.success(request, 'Đã cập nhật topping.')
            return redirect('/manager/menu/?tab=toppings')

    return render(
        request,
        'Manager/menu_form.html',
        {
            'account': request.staff_account,
            'active_section': 'menu',
            'form': form,
            'page_title': f"Sửa topping: {topping['topping_name']}",
            'page_eyebrow': 'THỰC ĐƠN · TOPPING',
            'submit_label': 'Cập nhật topping',
            'cancel_url': '/manager/menu/?tab=toppings',
        },
    )