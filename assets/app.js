document.addEventListener('click', function (event) {
  const button = event.target.closest('[data-domain]');
  if (!button) return;
  const input = document.getElementById('domain');
  if (input) {
    input.value = button.dataset.domain;
    input.focus();
  }
});

(function () {
  const form = document.getElementById('domain-test-form');
  if (!form) return;

  const input = document.getElementById('domain');
  const submit = document.getElementById('domain-test-submit');
  const status = document.getElementById('domain-test-status');
  const resultBox = document.getElementById('domain-test-result');
  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));
  const labels = { trusted: 'Confiable', suspicious: 'Sospechoso', malicious: 'Malicioso' };

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const domain = input.value.trim();
    if (!domain) {
      input.focus();
      return;
    }

    submit.disabled = true;
    submit.textContent = 'Analizando…';
    resultBox.hidden = true;
    status.textContent = 'Consultando al asistente IA…';
    status.className = 'test-status is-loading';

    try {
      const response = await fetch('api/test_domain.php', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
        body: JSON.stringify({ domain })
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || 'No fue posible analizar el dominio.');

      const r = payload.result || {};
      const score = Math.max(0, Math.min(100, Number(r.risk_score) || 0));
      const cls = ['trusted', 'suspicious', 'malicious'].includes(r.classification) ? r.classification : 'suspicious';
      const reasons = Array.isArray(r.reasons) && r.reasons.length ? r.reasons : ['Sin señales adicionales.'];
      const source = r.source === 'allowlist' ? 'Lista de confianza'
        : r.source === 'blocklist' || r.source === 'urlhaus' ? 'Lista de amenazas'
        : r.source === 'fallback' ? 'Sin análisis IA' : 'Modelo de aprendizaje automático';
      const action = r.action === 'blocked' ? 'Recomendación: bloquear' : 'Recomendación: permitir';
      const testId = Number.parseInt(r.test_id, 10) || 0;

      resultBox.innerHTML = `
        <div class="test-result-head">
          <div><span class="test-domain-label">Dominio analizado</span><h3>${esc(r.domain || domain)}</h3></div>
          <span class="badge badge-${cls}">${labels[cls]}</span>
        </div>
        <div class="test-score-row">
          <div class="test-score test-score-${cls}"><strong>${score}%</strong><small>riesgo estimado</small></div>
          <div class="test-score-copy"><b>${score >= 80 ? 'Riesgo alto' : score >= 60 ? 'Riesgo moderado' : 'Riesgo bajo'}</b><p>${esc(action)} · ${esc(source)}</p></div>
        </div>
        <div class="test-meter"><span class="meter-${cls}" style="width:${score}%"></span></div>
        <h4>Señales detectadas</h4>
        <ul>${reasons.map((reason) => `<li>${esc(reason)}</li>`).join('')}</ul>
        <div class="feedback-box" data-test-id="${testId}">
          <b>¿El resultado es correcto?</b>
          <div class="feedback-actions">
            <button type="button" class="button button-light" data-feedback="trusted" ${testId ? '' : 'disabled'}>Es seguro</button>
            <button type="button" class="button button-light" data-feedback="malicious" ${testId ? '' : 'disabled'}>Es phishing</button>
          </div>
          <p class="feedback-status" aria-live="polite">Tu corrección se guardará para revisión y posible reentrenamiento.</p>
        </div>
      `;
      resultBox.hidden = false;
      status.textContent = 'Análisis guardado.';
      status.className = 'test-status is-success';
    } catch (error) {
      status.textContent = error.message || 'Error al realizar la prueba.';
      status.className = 'test-status is-error';
    } finally {
      submit.disabled = false;
      submit.textContent = 'Analizar';
    }
  });

  resultBox.addEventListener('click', async (event) => {
    const button = event.target.closest('[data-feedback]');
    if (!button) return;
    const feedbackBox = button.closest('[data-test-id]');
    const feedbackStatus = feedbackBox?.querySelector('.feedback-status');
    const testId = Number.parseInt(feedbackBox?.dataset.testId || '0', 10);
    const label = button.dataset.feedback;
    if (!testId || !['trusted', 'malicious'].includes(label)) return;

    feedbackBox.querySelectorAll('button[data-feedback]').forEach((item) => { item.disabled = true; });
    if (feedbackStatus) feedbackStatus.textContent = 'Guardando corrección…';
    try {
      const response = await fetch('api/feedback.php', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
        body: JSON.stringify({ test_id: testId, label })
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || 'No se pudo guardar la corrección.');
      if (feedbackStatus) feedbackStatus.textContent = 'Corrección guardada. Queda pendiente de revisión antes de entrenar el modelo.';
    } catch (error) {
      if (feedbackStatus) feedbackStatus.textContent = error.message || 'No se pudo guardar la corrección.';
      feedbackBox.querySelectorAll('button[data-feedback]').forEach((item) => { item.disabled = false; });
    }
  });
})();
