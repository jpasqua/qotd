(() => {
  const params = new URLSearchParams(location.search);
  for (const [param, property] of [['background', '--background'], ['text', '--text'], ['accent', '--accent']]) {
    const value = params.get(param);
    if (value && /^[0-9a-f]{6}$/i.test(value)) document.documentElement.style.setProperty(property, `#${value}`);
  }
  const allowfigs = params.get('allowfigs')?.toLowerCase() === 'false' ? 'false' : 'true';
  const figureonly = params.get('figureonly')?.toLowerCase() === 'true' ? 'true' : 'false';
  const states = {};
  let current = 'technician';
  let requestId = 0;
  const el = id => document.getElementById(id);
  const answerForm = el('answer-form');

  function render() {
    const state = states[current];
    el('question-area').setAttribute('aria-busy', String(!state || state.loading));
    el('question-id').textContent = state?.question?.id ? `[${state.question.id}] ` : '';
    el('question').textContent = state?.error || (state?.question?.question ?? 'Loading question…');
    el('answers').replaceChildren();
    el('result').textContent = '';
    el('figure-container').hidden = true;
    answerForm.hidden = !state || state.loading;
    if (!state?.question || state.loading) return;
    const q = state.question;
    if (q.figure) {
      el('figure').href = `figures/${encodeURIComponent(current)}/${encodeURIComponent(q.figure)}`;
      el('figure-container').hidden = false;
    }
    q.answers.forEach((answer, i) => {
      const label = document.createElement('label');
      label.className = 'answer';
      if (state.answered && i === q.correct) label.classList.add('answer-correct');
      if (state.answered && i === state.selected && i !== q.correct) label.classList.add('answer-incorrect');
      const input = document.createElement('input');
      input.type = 'radio'; input.name = 'answer'; input.value = i;
      input.checked = state.selected === i;
      input.disabled = state.answered;
      input.addEventListener('change', () => {
        state.selected = i; state.answered = true; render();
        fetch('api/answer', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ c: current, q: q.id, ok: i === q.correct, fig: Boolean(q.figure) }),
          keepalive: true }).catch(() => {});
      });
      const text = document.createElement('span');
      const prefix = document.createElement('strong');
      prefix.textContent = `${String.fromCharCode(65 + i)}.`;
      text.append(prefix, ` ${answer}`);
      label.append(input, text); el('answers').append(label);
    });
    if (state.answered) {
      const correct = q.correct;
      el('result').textContent = state.selected === correct ? 'Correct!' : `Not quite. The correct answer is ${String.fromCharCode(65 + correct)}.`;
      el('result').className = state.selected === correct ? 'correct' : 'incorrect';
    }
  }
  async function loadQuestion(licenseClass) {
    const previous = states[licenseClass]?.question?.id;
    const token = ++requestId;
    states[licenseClass] = { loading: true, token };
    if (current === licenseClass) render();
    const query = new URLSearchParams({ class: licenseClass, allowfigs, figureonly });
    if (previous) query.set('previous', previous);
    try {
      const response = await fetch(`api/question?${query}`, { cache: 'no-store' });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Unable to load a question.');
      if (states[licenseClass]?.token !== token) return;
      states[licenseClass] = { question: data, selected: null, answered: false };
    } catch (error) {
      if (states[licenseClass]?.token !== token) return;
      states[licenseClass] = { error: error.message || 'Unable to load a question.' };
    }
    if (current === licenseClass) render();
  }
  document.querySelectorAll('input[name="class"]').forEach(input => input.addEventListener('change', () => {
    current = input.value;
    if (!states[current]) loadQuestion(current); else render();
  }));
  answerForm.addEventListener('submit', event => event.preventDefault());
  el('figure').addEventListener('click', event => {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const question = states[current]?.question;
    if (!question?.figure) return;
    const viewer = new URL('figure-view', location.href);
    viewer.searchParams.set('class', current);
    viewer.searchParams.set('figure', question.figure);
    const width = Math.min(1000, Math.max(200, Math.floor((screen.availWidth || 2000) / 2)));
    const height = Math.min(800, Math.max(200, Math.floor((screen.availHeight || 1600) / 2)));
    const popup = window.open(viewer.href, '_blank', `popup,width=${width},height=${height}`);
    if (popup) {
      popup.opener = null;
      event.preventDefault();
    }
  });
  el('refresh').addEventListener('click', event => { event.preventDefault(); loadQuestion(current); });
  loadQuestion(current);
})();
