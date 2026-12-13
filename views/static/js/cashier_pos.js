(function () {
  function formatVnd(amount) {
    const safe = Math.round(Number(amount) || 0);
    return safe.toLocaleString('vi-VN') + ' ₫';
  }

  function initPromoQuickPick() {
    const promoForm = document.getElementById('promo-apply-form');
    const promoInput = document.getElementById('promo-code-input');
    if (!promoForm || !promoInput) {
      return;
    }

    document.querySelectorAll('.js-pick-promo').forEach(function (button) {
      button.addEventListener('click', function () {
        const code = button.getAttribute('data-promo-code');
        if (!code) {
          return;
        }
        promoInput.value = code;
        promoForm.submit();
      });
    });
  }

  function initPaymentWorkstation() {
    const section = document.getElementById('cashier-payment-section');
    const paymentForm = document.getElementById('cashier-payment-form');
    if (!section || !paymentForm) {
      return;
    }

    const totalAmount = Number(section.getAttribute('data-total-amount')) || 0;
    const methodRadios = paymentForm.querySelectorAll('input[name="payment_method"]');
    const methodCards = paymentForm.querySelectorAll('[data-method-card]');
    const cashFields = document.getElementById('cash-payment-fields');
    const qrFields = document.getElementById('qr-payment-fields');
    const cashInput = document.getElementById('cash-received-input');
    const txRefInput = document.getElementById('transaction-ref-input');
    const changeBox = document.getElementById('cash-change-box');
    const changeLabel = document.getElementById('cash-change-label');
    const changeValue = document.getElementById('cash-change-value');
    const clientError = document.getElementById('payment-client-error');

    const payModal = document.getElementById('pay-confirm-modal');
    const openPayBtn = document.getElementById('open-pay-confirm-btn');
    const submitPayBtn = document.getElementById('submit-pay-confirm-btn');

    const confirmMethodText = document.getElementById('confirm-method-text');
    const confirmCashRow = document.getElementById('confirm-cash-row');
    const confirmCashText = document.getElementById('confirm-cash-text');
    const confirmChangeRow = document.getElementById('confirm-change-row');
    const confirmChangeText = document.getElementById('confirm-change-text');
    const confirmRefRow = document.getElementById('confirm-ref-row');
    const confirmRefText = document.getElementById('confirm-ref-text');

    function getSelectedMethod() {
      const checked = paymentForm.querySelector('input[name="payment_method"]:checked');
      return checked ? checked.value : 'Tiền mặt';
    }

    function clearClientError() {
      if (clientError) {
        clientError.hidden = true;
        clientError.textContent = '';
      }
    }

    function showClientError(message) {
      if (clientError) {
        clientError.textContent = message;
        clientError.hidden = false;
      }
    }

    function updateChangeDisplay() {
      if (!cashInput || !changeBox || !changeLabel || !changeValue) {
        return;
      }
      const received = Number(cashInput.value);
      if (cashInput.value === '' || Number.isNaN(received)) {
        changeBox.classList.add('is-short');
        changeLabel.textContent = 'Chưa nhập số tiền khách đưa';
        changeValue.textContent = formatVnd(0);
        return;
      }

      const diff = received - totalAmount;
      if (diff < 0) {
        changeBox.classList.add('is-short');
        changeLabel.textContent = 'Còn thiếu';
        changeValue.textContent = formatVnd(Math.abs(diff));
      } else {
        changeBox.classList.remove('is-short');
        changeLabel.textContent = 'Tiền thối lại khách';
        changeValue.textContent = formatVnd(diff);
      }
    }

    function syncMethodUi() {
      const method = getSelectedMethod();
      const isCash = method === 'Tiền mặt';

      methodCards.forEach(function (card) {
        const radio = card.querySelector('input[name="payment_method"]');
        card.classList.toggle('is-selected', Boolean(radio && radio.checked));
      });

      if (cashFields) {
        cashFields.hidden = !isCash;
      }
      if (qrFields) {
        qrFields.hidden = isCash;
      }
      if (cashInput) {
        cashInput.required = isCash;
      }
      clearClientError();
      updateChangeDisplay();
    }

    methodRadios.forEach(function (radio) {
      radio.addEventListener('change', syncMethodUi);
    });

    if (cashInput) {
      cashInput.addEventListener('input', function () {
        clearClientError();
        updateChangeDisplay();
      });
    }

    document.querySelectorAll('.js-quick-cash').forEach(function (button) {
      button.addEventListener('click', function () {
        if (!cashInput) {
          return;
        }
        cashInput.value = button.getAttribute('data-amount') || '0';
        clearClientError();
        updateChangeDisplay();
      });
    });

    if (openPayBtn && payModal) {
      openPayBtn.addEventListener('click', function () {
        clearClientError();
        const method = getSelectedMethod();
        const isCash = method === 'Tiền mặt';

        if (isCash) {
          const received = Number(cashInput ? cashInput.value : '');
          if (!cashInput || cashInput.value.trim() === '' || Number.isNaN(received)) {
            showClientError('Vui lòng nhập số tiền khách đưa.');
            if (cashInput) {
              cashInput.focus();
            }
            return;
          }
          if (received < totalAmount) {
            showClientError(
              'Số tiền khách đưa còn thiếu ' + formatVnd(totalAmount - received) + '.'
            );
            cashInput.focus();
            return;
          }
          if (confirmCashRow) confirmCashRow.hidden = false;
          if (confirmChangeRow) confirmChangeRow.hidden = false;
          if (confirmRefRow) confirmRefRow.hidden = true;
          if (confirmCashText) confirmCashText.textContent = formatVnd(received);
          if (confirmChangeText) {
            confirmChangeText.textContent = formatVnd(received - totalAmount);
          }
        } else {
          if (confirmCashRow) confirmCashRow.hidden = true;
          if (confirmChangeRow) confirmChangeRow.hidden = true;
          const refVal = txRefInput ? txRefInput.value.trim() : '';
          if (confirmRefRow) confirmRefRow.hidden = false;
          if (confirmRefText) confirmRefText.textContent = refVal || 'Không nhập mã tham chiếu';
        }

        if (confirmMethodText) {
          confirmMethodText.textContent = method;
        }

        payModal.hidden = false;
      });
    }

    if (submitPayBtn) {
      submitPayBtn.addEventListener('click', function () {
        submitPayBtn.disabled = true;
        submitPayBtn.textContent = 'Đang xử lý thanh toán...';
        paymentForm.submit();
      });
    }

    syncMethodUi();
  }

  function initModals() {
    const cancelModal = document.getElementById('cancel-order-modal');
    const openCancelBtn = document.getElementById('open-cancel-modal-btn');

    if (openCancelBtn && cancelModal) {
      openCancelBtn.addEventListener('click', function () {
        cancelModal.hidden = false;
        const textarea = cancelModal.querySelector('textarea');
        if (textarea) {
          textarea.focus();
        }
      });
    }

    document.querySelectorAll('.cashier-modal').forEach(function (modal) {
      modal.querySelectorAll('[data-close-modal]').forEach(function (closer) {
        closer.addEventListener('click', function () {
          modal.hidden = true;
        });
      });
    });

    document.addEventListener('keydown', function (event) {
      if (event.key !== 'Escape') {
        return;
      }
      document.querySelectorAll('.cashier-modal').forEach(function (modal) {
        if (!modal.hidden) {
          modal.hidden = true;
        }
      });
    });
  }

  function initPrintReceipt() {
    const printBtn = document.getElementById('print-receipt-btn');
    const statusEl = document.getElementById('print-status-message');
    if (!printBtn) {
      return;
    }

    printBtn.addEventListener('click', function () {
      if (statusEl) {
        const now = new Date().toLocaleTimeString('vi-VN');
        statusEl.textContent = 'Đã gửi lệnh in hóa đơn lúc ' + now + '.';
        statusEl.hidden = false;
      }
      window.print();
    });

    window.addEventListener('afterprint', function () {
      if (statusEl) {
        const now = new Date().toLocaleTimeString('vi-VN');
        statusEl.textContent = 'Hoàn tất thao tác hộp thoại in hóa đơn lúc ' + now + '.';
        statusEl.hidden = false;
      }
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    initPromoQuickPick();
    initPaymentWorkstation();
    initModals();
    initPrintReceipt();
  });
})();
