const thread = document.getElementById('chatContainer');
const form = document.getElementById('messageForm');
const input = form.elements.message;
const send = form.querySelector('button[type="submit"]');
const statusText = document.getElementById('chatStatus');
let refreshing = false;
let failedText = null;

async function refreshMessages(scrollToLatest = false) {
    if (refreshing) return;
    refreshing = true;
    try {
        const url = new URL(window.location.href);
        url.searchParams.set('after', thread.lastElementChild?.dataset.messageId || '0');
        const response = await fetch(url);
        if (!response.ok) return;
        const data = await response.json();
        if (!data.html.trim()) return;

        const nearBottom = thread.scrollHeight - thread.scrollTop - thread.clientHeight < 60;
        document.getElementById('emptyChat')?.remove();
        thread.insertAdjacentHTML('beforeend', data.html);
        if (nearBottom || scrollToLatest) thread.scrollTop = thread.scrollHeight;
    } catch {
        return;
    } finally {
        refreshing = false;
    }
}

form.addEventListener('submit', async event => {
    event.preventDefault();
    const text = input.value;
    if (send.disabled || !text.trim()) return;
    if (failedText !== null && text !== failedText) {
        const bytes = crypto.getRandomValues(new Uint8Array(16));
        form.elements.client_id.value = Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');
    }

    const body = new FormData(form);
    send.disabled = true;
    input.readOnly = true;
    input.value = '';
    statusText.textContent = 'Sending…';
    try {
        const response = await fetch(form.action, {method: 'POST', body});
        if (!response.ok || !(response.headers.get('Content-Type') || '').includes('application/json')) {
            throw new Error('Send failed');
        }
        const result = await response.json();
        if (!result.success) throw new Error('Send failed');
        form.elements.client_id.value = result.next_client_id;
        failedText = null;
        statusText.textContent = '';
        await refreshMessages(true);
    } catch {
        failedText = text;
        input.value = text;
        statusText.textContent = 'Could not confirm delivery. Press Send to retry.';
    } finally {
        input.readOnly = false;
        send.disabled = false;
    }
});

thread.scrollTop = thread.scrollHeight;
setInterval(() => {
    if (!document.hidden) refreshMessages();
}, 3000);
document.addEventListener('visibilitychange', () => {
    if (!document.hidden) refreshMessages();
});
