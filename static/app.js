const $ = (id) => document.getElementById(id);
let selectedFile = null;

const fileInput = $('chartFile');
const preview = $('preview');
const removeImage = $('removeImage');
const analyzeBtn = $('analyzeBtn');
const loading = $('loading');
const errorBox = $('error');
const resultCard = $('result');

fileInput.addEventListener('change', () => {
  const file = fileInput.files?.[0];
  clearError();
  if (!file) return;
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
    showError('Formato não suportado. Escolha JPG, PNG ou WebP.');
    fileInput.value = '';
    return;
  }
  if (file.size > 8 * 1024 * 1024) {
    showError('A imagem ultrapassa 8 MB. Envie uma captura menor.');
    fileInput.value = '';
    return;
  }
  selectedFile = file;
  preview.src = URL.createObjectURL(file);
  preview.style.display = 'block';
  removeImage.style.display = 'block';
});

removeImage.addEventListener('click', () => {
  if (preview.src.startsWith('blob:')) URL.revokeObjectURL(preview.src);
  selectedFile = null;
  fileInput.value = '';
  preview.removeAttribute('src');
  preview.style.display = 'none';
  removeImage.style.display = 'none';
});

$('appToken').value = localStorage.getItem('derivChartAppToken') || '';
$('appToken').addEventListener('change', () => localStorage.setItem('derivChartAppToken', $('appToken').value.trim()));

analyzeBtn.addEventListener('click', analyzeChart);
$('clearHistory').addEventListener('click', () => {
  localStorage.removeItem('derivChartHistory');
  renderHistory();
});

async function analyzeChart() {
  clearError();
  if (!selectedFile) return showError('Selecione uma captura de tela do gráfico primeiro.');
  const appToken = $('appToken').value.trim();
  if (!appToken) return showError('Informe a senha privada do app. Ela é configurada pelo administrador do servidor.');

  const form = new FormData();
  form.append('image', selectedFile, selectedFile.name || 'chart.png');
  form.append('market', $('market').value.trim());
  form.append('candle_timeframe', $('candle').value);
  form.append('contract_duration', $('duration').value);
  form.append('current_price', $('price').value.trim());
  form.append('analysis_style', $('style').value);
  form.append('notes', $('notes').value.trim());

  analyzeBtn.disabled = true;
  loading.style.display = 'flex';
  $('loadingText').textContent = 'Analisando estrutura, tendência e zonas de preço…';
  resultCard.style.display = 'none';
  try {
    const response = await fetch('/api/analyze', {
      method: 'POST',
      headers: { 'X-App-Token': appToken },
      body: form
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || 'Não foi possível analisar a imagem.');
    showResult(data);
  } catch (err) {
    showError(err.message || 'Falha de conexão. Verifique a internet e tente novamente.');
  } finally {
    analyzeBtn.disabled = false;
    loading.style.display = 'none';
  }
}

function showResult(data) {
  const direction = String(data.direction || 'WAIT').toUpperCase();
  const label = direction === 'RISE' ? 'RISE · COMPRA' : direction === 'FALL' ? 'FALL · VENDA' : 'AGUARDAR';
  const signal = $('signal');
  signal.textContent = label;
  signal.className = 'signal ' + (direction === 'RISE' ? 'rise' : direction === 'FALL' ? 'fall' : 'wait');
  $('resultBody').textContent = data.analysis || 'A IA não retornou uma análise em texto.';
  $('time').textContent = new Date().toLocaleTimeString('pt-BR', {hour:'2-digit', minute:'2-digit'});
  resultCard.style.display = 'block';
  resultCard.scrollIntoView({behavior:'smooth', block:'start'});
  const history = JSON.parse(localStorage.getItem('derivChartHistory') || '[]');
  history.unshift({ direction, market: $('market').value.trim() || 'Mercado', time: new Date().toISOString(), duration: $('duration').value });
  localStorage.setItem('derivChartHistory', JSON.stringify(history.slice(0, 8)));
  renderHistory();
}

function renderHistory() {
  const history = JSON.parse(localStorage.getItem('derivChartHistory') || '[]');
  $('historyCard').style.display = history.length ? 'block' : 'none';
  $('history').innerHTML = '';
  for (const item of history) {
    const row = document.createElement('div');
    row.className = 'history-item';
    const left = document.createElement('span');
    const right = document.createElement('span');
    const strong = document.createElement('b');
    strong.textContent = item.direction === 'RISE' ? 'RISE' : item.direction === 'FALL' ? 'FALL' : 'AGUARDAR';
    const small = document.createElement('small');
    small.textContent = ' · ' + item.market;
    left.append(strong, small);
    right.textContent = new Date(item.time).toLocaleString('pt-BR', {day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'});
    row.append(left, right);
    $('history').append(row);
  }
}
function showError(message) { errorBox.textContent = message; errorBox.style.display = 'block'; }
function clearError() { errorBox.textContent = ''; errorBox.style.display = 'none'; }

renderHistory();
if ('serviceWorker' in navigator && location.protocol.startsWith('http')) {
  window.addEventListener('load', () => navigator.serviceWorker.register('/static/sw.js').catch(() => {}));
}
