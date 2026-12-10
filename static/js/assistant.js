function setupRentalChat() {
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
    let pendingTurn = null;
    let submittedQuestion = '';

    function setWaiting(waiting) {
        input.readOnly = waiting;
        send.disabled = waiting;
        status.textContent = waiting ? 'Finding a reply…' : '';
        if (reset) reset.disabled = waiting;
        if (welcome) welcome.hidden = waiting;
    }

    function showUserMessage(text) {
        const turn = document.createElement('div');
        turn.className = 'chat-turn chat-turn--user';
        const label = document.createElement('strong');
        label.textContent = 'You';
        const message = document.createElement('p');
        message.textContent = text;
        turn.append(label, message);
        thread.append(turn);
        thread.scrollTop = thread.scrollHeight;
        return turn;
    }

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
        if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return;
        if (!window.matchMedia('(pointer: fine)').matches) return;
        event.preventDefault();
        if (!send.disabled) form.requestSubmit();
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
        input.value = '';
        setWaiting(true);
        pendingTurn = showUserMessage(submittedQuestion.trim());
    });

    form.addEventListener('formdata', (event) => {
        if (submittedQuestion) event.formData.set(input.name, submittedQuestion);
    });

    window.addEventListener('pageshow', (event) => {
        if (!event.persisted || !send.disabled) return;
        input.value = submittedQuestion;
        submittedQuestion = '';
        setWaiting(false);
        if (pendingTurn) pendingTurn.remove();
        pendingTurn = null;
    });
}

setupRentalChat();
