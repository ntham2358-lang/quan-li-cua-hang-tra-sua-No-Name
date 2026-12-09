from datetime import timedelta
from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from controllers.Manager.manager_decorators import manager_required
from controllers.Manager.report_approval_forms import (
    ApprovalFilterForm,
    ApprovalRequestForm,
    ManagerReportFilterForm,
)
from models.Manager.report_approval_model import (
    ApprovalValidationError,
    approval_summary,
    create_approval_request,
    get_best_selling_products,
    get_inventory_report,
    get_revenue_report,
    get_staff_work_hours_report,
    list_approval_requests,
)


def _format_vnd(value):
    return f'{int(value or 0):,}'.replace(',', '.') + ' ₫'


def _format_qty(value):
    if value is None:
        return '0'
    text = f'{value:.3f}'.rstrip('0').rstrip('.')
    return text or '0'


# ---------------------------------------------------------------------------
# Gửi & theo dõi yêu cầu phê duyệt lên Owner
# ---------------------------------------------------------------------------

@manager_required
def manager_approvals(request):
    filter_form = ApprovalFilterForm(request.GET or None)
    status = None
    request_type = None
    if filter_form.is_valid():
        status = filter_form.cleaned_data.get('status') or None
        request_type = filter_form.cleaned_data.get('request_type') or None

    requests_list = list_approval_requests(
        status=status,
        request_type=request_type,
    )
    summary = approval_summary()

    return render(
        request,
        'Manager/approvals.html',
        {
            'account': request.staff_account,
            'active_section': 'approvals',
            'create_form': ApprovalRequestForm(),
            'filter_form': filter_form,
            'requests_list': requests_list,
            'summary': summary,
        },
    )


@manager_required
@require_POST
def manager_approval_create(request):
    form = ApprovalRequestForm(request.POST)
    if form.is_valid():
        try:
            request_id = create_approval_request(
                staff_id=request.staff_account['staff_id'],
                request_type=form.cleaned_data['request_type'],
                content=form.cleaned_data['content'],
                reference_id=form.cleaned_data.get('reference_id'),
            )
        except ApprovalValidationError as error:
            messages.error(request, error.message)
        else:
            messages.success(
                request,
                f'Đã gửi yêu cầu phê duyệt #{request_id} lên Chủ cửa hàng.',
            )
    else:
        for field_errors in form.errors.values():
            for err in field_errors:
                messages.error(request, err)
    return redirect('manager-approvals')


# ---------------------------------------------------------------------------
# Báo cáo doanh thu, bán chạy, tồn kho, giờ công
# ---------------------------------------------------------------------------

@manager_required
def manager_reports(request):
    tab = request.GET.get('tab', 'revenue')
    if tab not in ('revenue', 'inventory', 'staff'):
        tab = 'revenue'

    today = timezone.localdate()
    default_start = today - timedelta(days=6)
    default_end = today

    has_query = any(
        key in request.GET for key in ('start_date', 'end_date', 'payment_method')
    )
    filter_form = ManagerReportFilterForm(request.GET if has_query else None)

    revenue_report = None
    best_sellers = []
    if tab == 'revenue':
        if has_query:
            if filter_form.is_valid():
                start_date = filter_form.cleaned_data['start_date']
                end_date = filter_form.cleaned_data['end_date']
                payment_method = filter_form.cleaned_data['payment_method']
            else:
                start_date = None
                end_date = None
                payment_method = 'all'
        else:
            start_date = default_start
            end_date = default_end
            payment_method = 'all'

        if start_date and end_date:
            revenue_report = get_revenue_report(
                start_date, end_date, payment_method
            )
            for row in revenue_report['rows']:
                for key in ('gross_collected', 'total_discount', 'net_revenue'):
                    row[f'{key}_formatted'] = _format_vnd(row[key])
            for key in ('gross_collected', 'total_discount', 'net_revenue'):
                revenue_report['totals'][f'{key}_formatted'] = _format_vnd(
                    revenue_report['totals'][key]
                )

            best_sellers = get_best_selling_products(start_date, end_date)
            for item in best_sellers:
                item['revenue_formatted'] = _format_vnd(item['revenue'])

    inventory_report = None
    if tab == 'inventory':
        inventory_report = get_inventory_report()
        for row in inventory_report['movement_rows']:
            row['total_in_label'] = _format_qty(row['total_in'])
            row['total_out_label'] = _format_qty(row['total_out'])
            row['current_stock_label'] = _format_qty(row['current_stock'])
        for row in inventory_report['low_stock_rows']:
            row['stock_label'] = _format_qty(row['stock_quantity'])
            row['threshold_label'] = _format_qty(row['min_threshold'])
            row['shortage_label'] = _format_qty(row['shortage_quantity'])

    staff_hours = []
    if tab == 'staff':
        staff_hours = get_staff_work_hours_report()

    return render(
        request,
        'Manager/reports.html',
        {
            'account': request.staff_account,
            'active_section': 'reports',
            'active_tab': tab,
            'filter_form': filter_form,
            'revenue_report': revenue_report,
            'best_sellers': best_sellers,
            'inventory_report': inventory_report,
            'staff_hours': staff_hours,
        },
    )