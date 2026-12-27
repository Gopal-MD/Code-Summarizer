const $ = id => document.getElementById(id);
const editor = $('editor'), paint = $('paint'), messages = $('messages'), question = $('question');
const initialNotice = $('notice').textContent;
let historyTurns = [], pending, archive, uploadVersion = 0;

function element(tag, text, style) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (style) node.className = style;
  return node;
}

function syncScroll() {
  paint.scrollTop = editor.scrollTop;
  paint.scrollLeft = editor.scrollLeft;
}
function renderCode() {
  const lines = editor.value.split('\n');
  $('count').textContent = lines.length + (lines.length === 1 ? ' line' : ' lines');
  // Skip tokenization for large inputs to keep typing responsive.
  const tokens = /(#.*|\/\/.*)|("[^"]*"|'[^']*')|\b(def|function|return|for|in|if|else|let|const|var|class|import|from|while|public|static|int|void)\b|(\b\d+\b)|(\b\w+(?=\())/g;
  if (lines.length > 3000) {
    paint.replaceChildren(element('span',lines.map((_,i) => i+1).join('\n'),'gutter'),document.createTextNode(editor.value));
    syncScroll();
    return;
  }
  const fragment = document.createDocumentFragment();
  const highlight = editor.value.length < 18000;
  lines.forEach((line, i) => {
    const row = element('div', '');
    row.dataset.n = i+1;
    let pos = 0;
    if (highlight) {
      for (const m of line.matchAll(tokens)) {
        row.append(line.slice(pos, m.index), element('span', m[0],
          m[1] ? 'comment' : m[2] ? 'str' : m[3] ? 'kw' : m[4] ? 'num' : 'fn'));
        pos = m.index + m[0].length;
      }
    }
    row.append(line.slice(pos));
    fragment.append(row);
  });
  paint.replaceChildren(fragment);
  syncScroll();
}
function selectLines(start, end) {
  const lines = editor.value.split('\n');
  if (start < 1 || end > lines.length || end < start) return;
  const offset = lines.slice(0,start-1).join('\n').length + (start > 1 ? 1 : 0);
  editor.focus();
  editor.setSelectionRange(offset,offset + lines.slice(start-1,end).join('\n').length);
  editor.scrollTop = Math.max(0,(start-3)*28);
}
function reply(text) {
  const box = element('div','','reply');
  const parts = /`([^`\n]+)`|\*?\bLines?\s+(\d+)(?:[-–](\d+))?\*?|\*\*([^*]+)\*\*/gi;
  let pos = 0;
  for (const m of text.matchAll(parts)) {
    box.append(text.slice(pos,m.index));
    if (m[2]) {
      const link = element('button',m[0].replaceAll('*',''),'ref');
      link.onclick = () => selectLines(+m[2],+(m[3] || m[2]));
      box.append(link);
    } else box.append(element(m[1] ? 'code' : 'strong',m[1] || m[4]));
    pos = m.index + m[0].length;
  }
  box.append(text.slice(pos));
  messages.append(box);
  return box;
}
function busy(on) {
  document.querySelectorAll('#send,#explain,#ideas button').forEach(button => button.disabled = on);
  messages.setAttribute('aria-busy',String(on));
}
function restart() {
  pending?.abort();
  pending = null;
  busy(false);
  historyTurns = [];
  question.value = '';
  $('status').textContent = 'New chat';
  messages.replaceChildren();
  reply(editor.value.trim() ? 'What would you like to understand? Try asking “Why do we need line 2?”' :
    'Add some code to get started. You can ask about the whole snippet or just one line.');
}
async function post(path, options) {
  const response = await fetch(path,{method:'POST',...options});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Request failed. Try again.');
  return result;
}
async function ask(prompt) {
  if (pending) return;
  if (!editor.value.trim()) { editor.focus(); return; }
  const controller = pending = new AbortController();
  const code = editor.value;
  if (!historyTurns.length) messages.replaceChildren();
  messages.append(element('div',prompt,'mine'));
  question.value = '';
  busy(true);
  $('status').textContent = 'Thinking…';
  const loading = element('small','Reading your code…');
  messages.append(loading);
  messages.scrollTop = messages.scrollHeight;
  if (innerWidth <= 850) messages.closest('section').scrollIntoView({block:'nearest'});
  try {
    const result = await post('/explain',{headers:{'Content-Type':'application/json'},
      signal:controller.signal,body:JSON.stringify({code,language:$('language').value,
        question:prompt,history:historyTurns})});
    if (controller !== pending) return;
    historyTurns = [...historyTurns,'You: '+prompt,'Tutor: '+result.summary].slice(-6);
    $('status').textContent = result.analysis_source === 'groq' ? 'Groq' : 'Local';
    loading.remove();
    const answer = reply(result.summary);
    if (result.analysis_note) messages.append(element('small',result.analysis_note));
    messages.scrollTop += answer.getBoundingClientRect().top - messages.getBoundingClientRect().top - 16;
  } catch (error) {
    if (controller !== pending) return;
    loading.textContent = 'Could not explain this code. '+error.message;
    $('status').textContent = 'Try again';
    if (!question.value) question.value = prompt;
  } finally {
    if (controller === pending) {pending = null; busy(false);}
  }
}
function loadCode(code) {
  if (code.length > 200000 || code.includes('\0')) throw new Error('Choose a text file under 200,000 characters.');
  editor.value = code;
  editor.scrollTop = editor.scrollLeft = 0;
  $('language').value = 'auto';
  renderCode();
  restart();
}
const files = $('files');
async function openFile(file, path) {
  const version = ++uploadVersion;
  $('notice').textContent = 'Reading file…';
  try {
    if (file.size > 4 * 1024 * 1024) throw new Error('Choose a file under 4 MB.');
    if (/\.zip$/i.test(file.name)) {
      const body = new FormData();
      body.append('project_file',file);
      if (path) body.append('selected_file',path);
      const result = await post('/project',{body});
      if (version !== uploadVersion) return;
      if (path) loadCode(result.code);
      else {
        if (!result.project_files.length) throw new Error('No files found.');
        archive = file;
        files.replaceChildren(new Option('Choose a project file…',''));
        for (const name of result.project_files) files.add(new Option(name,name));
        files.hidden = false;
        loadCode('');
        files.focus();
      }
    } else {
      const code = await file.text();
      if (version !== uploadVersion) return;
      loadCode(code);
      archive = null;
      files.hidden = true;
    }
    $('notice').textContent = initialNotice;
  } catch (error) {
    if (version === uploadVersion) {
      $('notice').textContent = error.message;
      if (path) files.value = '';
    }
  }
}
files.onchange = () => { if (files.value) openFile(archive,files.value); };
$('uploadBtn').onclick = () => $('uploadFile').click();
$('uploadFile').onchange = event => {
  const file = event.target.files[0];
  if (file) openFile(file);
  event.target.value = '';
};
$('clear').onclick = () => { ++uploadVersion; files.value = ''; loadCode(''); editor.focus(); };
$('reset').onclick = () => { restart(); question.focus(); };
$('language').onchange = restart;
editor.onscroll = syncScroll;
editor.oninput = () => { renderCode(); restart(); };
$('explain').onclick = () => ask('Explain this code in simple English.');
document.querySelectorAll('#ideas button').forEach(button => button.onclick = () => ask(button.textContent));
question.form.onsubmit = event => {event.preventDefault(); ask(question.value.trim() || 'Explain this code.');};
question.onkeydown = event => {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    question.form.requestSubmit();
  }
};

loadCode('def sum_even(numbers):\n    total = 0\n    for number in numbers:\n        if number % 2 == 0:\n            total += number\n    return total\n\nprint(sum_even([1, 2, 3, 4, 5, 6]))');

$('status').textContent = 'Example';
messages.replaceChildren();
const sample = 'This adds only the even numbers. The example prints `12`.**How it works**Line 2  Start at zero because we haven’t added anything yet.\n\nLines 3-4  Check each number. The `%` operator gives the remainder after division. A remainder of zero means the number is even.\n\nLine 5  Add each even number to the running total. Here that’s `2 + 4 + 6`.\n\nLines 6-8  Return the total to the caller, then print it.';
reply(sample);
historyTurns = ['Tutor: '+sample];
