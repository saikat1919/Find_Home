function scrollToBottom() {
    const chatContainer = document.getElementById('chatContainer');
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

scrollToBottom();

$('#messageForm').on('submit', function(e) {
    e.preventDefault();

    const messageInput = $(this).find('input[name="message"]');
    const message = messageInput.val().trim();

    if (!message) return;

    $.post(this.action, $(this).serialize(), function(data) {
        if (data.success) {
            const chatContainer = $('#chatContainer');
            const messageBubble = $('<div class="message sent">').append(
                $('<div class="message-content">').text(message),
                $('<small class="text-muted d-block mt-1">').text('Just now')
            );
            chatContainer.append(messageBubble);

            messageInput.val('');
            scrollToBottom();
        }
    });
});

setInterval(function() {
    location.reload();
}, 5000);

$('input[name="message"]').on('keypress', function(e) {
    if (e.which === 13) {
        $('#messageForm').submit();
    }
});
