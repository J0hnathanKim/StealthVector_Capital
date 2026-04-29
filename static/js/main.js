// 주식 시세 ticker 복제 (무한 스크롤)
document.addEventListener('DOMContentLoaded', function () {
  const inner = document.querySelector('.ticker-inner');
  if (inner) {
    const clone = inner.cloneNode(true);
    inner.parentElement.appendChild(clone);
  }

  // 숫자 포맷 헬퍼
  window.fmtNum = n => Number(n).toLocaleString('ko-KR');
  window.fmtRate = r => {
    const v = parseFloat(r);
    return (v >= 0 ? '▲ ' : '▼ ') + Math.abs(v).toFixed(2) + '%';
  };

  // 주식 거래 패널
  initTradingPanel();

  // 주문 결과 토스트
  window.showToast = function(msg, success) {
    const el = document.getElementById('orderToast');
    if (!el) return;
    el.querySelector('.toast-body').textContent = msg;
    el.className = 'toast align-items-center text-white border-0 show ' +
                   (success ? 'bg-success' : 'bg-danger');
    setTimeout(() => el.classList.remove('show'), 3000);
  };
});

function initTradingPanel() {
  const stockSelect = document.getElementById('stockSelect');
  if (!stockSelect) return;

  const priceInput    = document.getElementById('inputPrice');
  const qtyInput      = document.getElementById('inputQty');
  const totalDisplay  = document.getElementById('totalAmount');
  const orderTypeInput = document.getElementById('orderTypeInput');
  const tabs          = document.querySelectorAll('.order-tab');

  // 탭 전환
  tabs.forEach(tab => {
    tab.addEventListener('click', () => {
      tabs.forEach(t => t.className = 'order-tab');
      const type = tab.dataset.type;
      orderTypeInput.value = type;
      if (type === 'buy') {
        tab.classList.add('active-buy');
        document.getElementById('submitBtn').className = 'btn btn-buy w-100 mt-3';
        document.getElementById('submitBtn').textContent = '매수';
      } else {
        tab.classList.add('active-sell');
        document.getElementById('submitBtn').className = 'btn btn-sell w-100 mt-3';
        document.getElementById('submitBtn').textContent = '매도';
      }
    });
  });

  // 종목 선택 → 가격 자동 입력
  stockSelect.addEventListener('change', function () {
    const code = this.value;
    if (!code) return;
    fetch(`/api/stock/${code}`)
      .then(r => r.json())
      .then(data => {
        priceInput.value = data.price;
        document.getElementById('selectedStockName').textContent = data.name;
        document.getElementById('selectedStockChange').textContent = fmtRate(data.change_rate);
        document.getElementById('selectedStockChange').className =
          'ms-2 ' + (data.change_rate >= 0 ? 'text-red' : 'text-blue');
        calcTotal();
      });
  });

  // 총금액 계산
  function calcTotal() {
    const p = parseFloat(priceInput.value) || 0;
    const q = parseInt(qtyInput.value) || 0;
    if (totalDisplay) totalDisplay.textContent = fmtNum(p * q) + '원';
  }
  if (priceInput) priceInput.addEventListener('input', calcTotal);
  if (qtyInput)   qtyInput.addEventListener('input', calcTotal);

  // 주문 폼 제출
  const orderForm = document.getElementById('orderForm');
  if (orderForm) {
    orderForm.addEventListener('submit', function (e) {
      e.preventDefault();
      const fd = new FormData(this);
      fetch('/trading/order', { method: 'POST', body: fd })
        .then(r => r.json())
        .then(data => {
          showToast(data.message, data.success);
          if (data.success) {
            setTimeout(() => location.reload(), 1500);
          }
        });
    });
  }
}

// 수량 빠른 선택 버튼
function setQty(val) {
  const qi = document.getElementById('inputQty');
  if (qi) { qi.value = val; qi.dispatchEvent(new Event('input')); }
}

// 계좌이체 금액 빠른 선택
function setAmount(val) {
  const ai = document.getElementById('transferAmount');
  if (ai) ai.value = val;
}

// 확인 다이얼로그
function confirmDelete(msg) {
  return confirm(msg || '정말 삭제하시겠습니까?');
}
