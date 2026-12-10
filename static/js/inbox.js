const activityUrl = document.currentScript.dataset.url;
const inboxPanel = document.querySelector('[data-inbox-panel]');
let loadingActivity = false;
let lastPanelHtml = inboxPanel ? inboxPanel.innerHTML.trim() : '';

function setBadge(id, count) {
    const badge = document.getElementById(id);
    badge.textContent = count;
    badge.hidden = count === 0;
}

async function refreshInbox() {
    if (document.hidden || loadingActivity) return;
    loadingActivity = true;
    try {
        const url = new URL(activityUrl, window.location.origin);
        if (inboxPanel) url.searchParams.set('panel', inboxPanel.dataset.inboxPanel);
        const response = await fetch(url);
        if (!response.ok || response.redirected) return;
        const data = await response.json();
        setBadge('chat-count', data.unread_chats);
        setBadge('notice-count', data.unread_notifications);
        if (inboxPanel && data.html.trim() !== lastPanelHtml) {
            inboxPanel.innerHTML = data.html;
            lastPanelHtml = data.html.trim();
        }
    } catch (error) {
        console.debug('Inbox update failed', error);
    } finally {
        loadingActivity = false;
    }
}

window.setInterval(refreshInbox, 5000);
document.addEventListener('visibilitychange', refreshInbox);
window.addEventListener('pageshow', event => {
    if (event.persisted) refreshInbox();
});
