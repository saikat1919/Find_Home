(() => {
    const chat = document.querySelector('.rental-chat');
    if (!chat) return;

    const thread = chat.querySelector('.rental-chat__thread');
    const form = chat.querySelector('.chat-composer');
    const input = form.elements.question;
    const prompts = chat.querySelector('.chat-prompts');
    const send = form.querySelector('button[type="submit"]');
    const status = form.querySelector('.chat-status');
    const reset = chat.querySelector('.new-chat');
    const welcome = thread.querySelector('.chat-welcome');
    let pending;
    let submittedQuestion = null;

    if (prompts) {
        prompts.hidden = false;
        prompts.addEventListener('click', (event) => {
            const prompt = event.target.closest('button');
            if (!prompt) return;
            input.value = prompt.textContent.trim();
            input.focus();
        });
    }

    const latest = chat.querySelector('#latest-question');
    if (latest && !window.location.hash) {
        thread.scrollTop += latest.getBoundingClientRect().top - thread.getBoundingClientRect().top - 16;
    }

    input.addEventListener('input', () => input.setCustomValidity(''));
    input.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' && !event.shiftKey && !event.isComposing &&
            window.matchMedia('(pointer: fine)').matches) {
            event.preventDefault();
            if (!send.disabled) form.requestSubmit();
        }
    });

    form.addEventListener('formdata', (event) => {
        if (submittedQuestion !== null) event.formData.set(input.name, submittedQuestion);
    });

    form.addEventListener('submit', (event) => {
        if (send.disabled) {
            event.preventDefault();
            return;
        }
        if (!input.value.trim()) {
            event.preventDefault();
            input.setCustomValidity('Write a message first.');
            input.reportValidity();
            return;
        }
        submittedQuestion = input.value;
        input.readOnly = true;
        input.value = '';
        send.disabled = true;
        status.textContent = 'Finding a reply…';
        if (reset) reset.disabled = true;
        if (welcome) welcome.hidden = true;
        pending = document.createElement('div');
        pending.className = 'chat-turn chat-turn--user';
        const label = document.createElement('strong');
        label.textContent = 'You';
        const message = document.createElement('p');
        message.textContent = submittedQuestion.trim();
        pending.append(label, message);
        thread.append(pending);
        thread.scrollTop = thread.scrollHeight;
    });

    window.addEventListener('pageshow', (event) => {
        if (!event.persisted || !send.disabled) return;
        input.value = submittedQuestion ?? '';
        submittedQuestion = null;
        input.readOnly = false;
        send.disabled = false;
        status.textContent = '';
        if (reset) reset.disabled = false;
        if (welcome) welcome.hidden = false;
        pending?.remove();
    });
})();
