from django.contrib import messages
from django.shortcuts import redirect, render

from controllers.Owner.owner_decorators import owner_required
from controllers.Owner.owner_forms import (
    ApprovalDecisionForm,
    RevenueFilterForm,
)
from models.Owner.approval_model import (
    ApprovalNotPendingError,
    get_decision_history,
    get_pending_approvals,
    resolve_approval,
)
from models.Owner.owner_dashboard_model import (
    get_owner_dashboard,
    get_revenue_report,
)


def _format_vnd(value):
    return f'{int(value or 0):,}'.replace(',', '.') + ' ₫'


def _format_money_rows(rows):
    for row in rows:
        for key in ('gross_collected', 'total_discount', 'net_revenue'):
            row[f'{key}_formatted'] = _format_vnd(row[key])
    return rows


@owner_required
def owner_dashboard(request):
    dashboard = get_owner_dashboard()
    dashboard['today']['net_revenue_formatted'] = _format_vnd(
        dashboard['today']['net_revenue']
    )
    dashboard['today']['total_discount_formatted'] = _format_vnd(
        dashboard['today']['total_discount']
    )
    for approval in dashboard['pending_approvals']:
        approval['content_preview'] = approval['content'][:180]

    return render(
        request,
        'Owner/dashboard.html',
        {
            'account': request.staff_account,
            'dashboard': dashboard,
            'active_section': 'dashboard',
        },
    )


@owner_required
def owner_revenue_report(request):
    form = RevenueFilterForm(request.GET or None)
    report = None
    if form.is_valid():
        report = get_revenue_report(
            form.cleaned_data['start_date'],
            form.cleaned_data['end_date'],
            form.cleaned_data['payment_method'],
        )
        _format_money_rows(report['rows'])
        for key in ('gross_collected', 'total_discount', 'net_revenue'):
            report['totals'][f'{key}_formatted'] = _format_vnd(
                report['totals'][key]
            )
    return render(
        request,
        'Owner/reports.html',
        {
            'account': request.staff_account,
            'active_section': 'reports',
            'form': form,
            'report': report,
        },
    )


@owner_required
def owner_approvals(request):
    if request.method == 'POST':
        form = ApprovalDecisionForm(request.POST)
        if form.is_valid():
            approved = form.cleaned_data['decision'] == 'approve'
            try:
                resolve_approval(
                    request_id=form.cleaned_data['request_id'],
                    owner_staff_id=request.staff_account['staff_id'],
                    user_id=request.staff_account['user_id'],
                    approved=approved,
                    resolution_note=form.cleaned_data['resolution_note'].strip(),
                    ip_address=request.META.get('REMOTE_ADDR') or None,
                )
            except ApprovalNotPendingError:
                messages.warning(
                    request,
                    'Yêu cầu này không còn ở trạng thái chờ duyệt.',
                )
            else:
                messages.success(
                    request,
                    'Đã duyệt yêu cầu.'
                    if approved else 'Đã từ chối yêu cầu.',
                )
            return redirect('owner-approvals')
        messages.error(request, 'Thao tác chưa hợp lệ, vui lòng thử lại.')

    return render(
        request,
        'Owner/approvals.html',
        {
            'account': request.staff_account,
            'active_section': 'approvals',
            'approvals': get_pending_approvals(),
            'decision_form': ApprovalDecisionForm(),
        },
    )


@owner_required
def owner_decision_history(request):
    return render(
        request,
        'Owner/decision_history.html',
        {
            'account': request.staff_account,
            'active_section': 'history',
            'decisions': get_decision_history(),
        },
    )
