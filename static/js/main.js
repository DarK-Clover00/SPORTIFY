// Main site utilities
document.addEventListener("DOMContentLoaded", function () {
    // Initial animations
    console.log("Sportify application initialized.");

    // Auto-hide flash messages after 5 seconds
    const flashes = document.querySelectorAll('.flash-alert');
    if (flashes.length > 0) {
        setTimeout(() => {
            flashes.forEach(flash => {
                flash.style.opacity = '0';
                setTimeout(() => flash.remove(), 300);
            });
        }, 5000);
    }
});

// -------------------------------------------
// Floating AI Chatbot Logic
// -------------------------------------------
document.addEventListener("DOMContentLoaded", function () {
    const chatWidget = document.getElementById("chatbot-widget");
    const chatHeader = document.getElementById("chat-header");
    const chatToggleBtn = document.getElementById("chat-toggle-btn");
    const chatMessages = document.getElementById("chat-messages");
    const chatInput = document.getElementById("chat-input");
    const chatSendBtn = document.getElementById("chat-send-btn");

    if (!chatWidget) return; // Prevent errors on pages without the widget

    // Toggle Chat Widget minimize/maximize
    function toggleChat() {
        chatWidget.classList.toggle("minimized");

        // Auto-greet if opening for the first time
        if (!chatWidget.classList.contains("minimized") && chatMessages.children.length === 0) {
            appendMessage("Hi! I’m your Sportify AI Coach. How can I help you today?", "bot");
        }

        // Focus input after opening
        if (!chatWidget.classList.contains("minimized")) {
            setTimeout(() => chatInput.focus(), 300);
        }
    }

    chatHeader.addEventListener("click", toggleChat);

    // Send Message
    async function sendMessage() {
        const messageText = chatInput.value.trim();
        if (!messageText) return;

        // 1. Render User Message
        appendMessage(messageText, "user");
        chatInput.value = ''; // clear input

        // 2. Render Typing Indicator
        const typingId = showTypingIndicator();

        // 3. Send to Backend API
        try {
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ message: messageText })
            });

            const data = await response.json();

            // Remove typing indicator
            removeElement(typingId);

            if (response.ok && data.reply) {
                appendMessage(data.reply, "bot");
            } else {
                appendMessage(data.error || "Sorry, I'm experiencing technical difficulties right now.", "error");
            }
        } catch (error) {
            console.error("Chat API Error:", error);
            removeElement(typingId);
            appendMessage("Failed to connect to the server. Check your network.", "error");
        }
    }

    // Enter key support
    chatInput.addEventListener("keypress", function (e) {
        if (e.key === "Enter") {
            sendMessage();
        }
    });

    chatSendBtn.addEventListener("click", sendMessage);

    // Helper: Append a message to the chat container
    function appendMessage(text, sender) {
        const msgDiv = document.createElement("div");
        msgDiv.classList.add("chat-message", sender);
        msgDiv.textContent = text; // textContent handles HTML escaping securely
        chatMessages.appendChild(msgDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight; // Auto-scroll to bottom
    }

    // Helper: Show typing dots
    function showTypingIndicator() {
        const id = 'typing-' + Date.now();
        const msgDiv = document.createElement("div");
        msgDiv.id = id;
        msgDiv.classList.add("typing-indicator");
        msgDiv.innerHTML = "<span></span><span></span><span></span>";
        chatMessages.appendChild(msgDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
        return id;
    }

    // Helper: Remove element
    function removeElement(id) {
        const el = document.getElementById(id);
        if (el) el.remove();
    }
});
