/**
 * whisper-bot.js - Global Interactive AI Companion
 */

(function() {
    const botHTML = `
        <div id="whisper-bot-trigger" class="whisper-bot-trigger">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="width: 24px; height: 24px;">
                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
            </svg>
        </div>
        <div id="whisper-bot-window" class="whisper-bot-window hidden">
            <div class="bot-header">
                <div class="bot-title">✨ AI Whisper Companion</div>
                <div style="display: flex; gap: 0.5rem; align-items: center;">
                    <button class="feedback-trigger-btn btn" id="bot-feedback-open" title="Give Feedback" style="padding: 2px 8px; border-radius: 12px; font-size: 11px;">Feedback</button>
                    <button class="whisper-close" id="bot-close">✕</button>
                </div>
            </div>
            <div class="bot-messages" id="bot-messages">
                <div class="bot-msg ai">Hi! I'm your AI Whisperer. How can I help you today? You can ask me how to use the system or check ticket statuses!</div>
            </div>
            <div id="feedback-form-area" class="feedback-area hidden">
                <div style="font-size: 0.85rem; font-weight: 600; margin-bottom: 0.5rem; color: var(--accent);">Share your feedback</div>
                <textarea id="feedback-text" class="form-control" placeholder="Tell us what you think..." style="font-size: 0.8rem; resize: none; margin-bottom: 0.5rem;" rows="3"></textarea>
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div class="rating-stars">
                        <span class="star" data-value="1">⭐</span>
                        <span class="star" data-value="2">⭐</span>
                        <span class="star" data-value="3">⭐</span>
                        <span class="star" data-value="4">⭐</span>
                        <span class="star" data-value="5">⭐</span>
                    </div>
                    <button id="submit-feedback-btn" class="btn btn-primary" style="padding: 0.3rem 0.8rem; font-size: 0.75rem;">Submit</button>
                </div>
            </div>
            <div class="bot-input-area" id="bot-input-container">
                <input type="text" id="bot-input" class="bot-input" placeholder="Ask anything...">
                <button id="bot-send" class="bot-send">Send</button>
            </div>
        </div>
    `;

    // Inject into body
    const div = document.createElement('div');
    div.innerHTML = botHTML;
    document.body.appendChild(div);

    const trigger = document.getElementById('whisper-bot-trigger');
    const windowEl = document.getElementById('whisper-bot-window');
    const closeBtn = document.getElementById('bot-close');
    const sendBtn = document.getElementById('bot-send');
    const input = document.getElementById('bot-input');
    const messages = document.getElementById('bot-messages');

    trigger.onclick = () => windowEl.classList.toggle('hidden');
    closeBtn.onclick = () => windowEl.classList.add('hidden');

    // Security: Hide bot if no token exists
    function checkAuth() {
        const token = localStorage.getItem('ai_ticket_token');
        if (!token) {
            trigger.style.display = 'none';
            windowEl.classList.add('hidden');
        } else {
            trigger.style.display = 'flex';
        }
    }
    checkAuth();
    // Re-check every few seconds or on focus
    window.addEventListener('focus', checkAuth);

    async function sendMessage() {
        const text = input.value.trim();
        if (!text) return;

        // Append user message
        const userDiv = document.createElement('div');
        userDiv.className = 'bot-msg user';
        userDiv.textContent = text;
        messages.appendChild(userDiv);
        input.value = '';
        messages.scrollTop = messages.scrollHeight;

        // Show typing
        const typingDiv = document.createElement('div');
        typingDiv.className = 'bot-msg ai';
        typingDiv.textContent = 'Thinking...';
        messages.appendChild(typingDiv);
        messages.scrollTop = messages.scrollHeight;

        try {
            const token = localStorage.getItem('ai_ticket_token');
            const resp = await fetch('/api/ai/whisper-chat', {
                method: 'POST',
                headers: { 
                    'Content-Type': 'application/json',
                    'Authorization': token ? `Bearer ${token}` : ''
                },
                body: JSON.stringify({ message: text })
            });
            const data = await resp.json();
            typingDiv.textContent = data.reply || "I'm sorry, I encountered an error.";
        } catch (err) {
            typingDiv.textContent = "I'm having trouble connecting to my brain right now.";
        }
        messages.scrollTop = messages.scrollHeight;
    }

    sendBtn.onclick = sendMessage;
    input.onkeypress = (e) => { if(e.key === 'Enter') sendMessage(); };

    // Feedback Logic
    const feedbackOpen = document.getElementById('bot-feedback-open');
    const feedbackArea = document.getElementById('feedback-form-area');
    const feedbackInput = document.getElementById('feedback-text');
    const feedbackSubmit = document.getElementById('submit-feedback-btn');
    const inputContainer = document.getElementById('bot-input-container');
    let selectedRating = 0;

    feedbackOpen.onclick = () => {
        feedbackArea.classList.toggle('hidden');
        inputContainer.classList.toggle('hidden');
        if (!feedbackArea.classList.contains('hidden')) {
            feedbackInput.focus();
        }
    };

    document.querySelectorAll('.star').forEach(star => {
        star.onclick = () => {
            selectedRating = parseInt(star.dataset.value);
            document.querySelectorAll('.star').forEach(s => {
                s.style.opacity = parseInt(s.dataset.value) <= selectedRating ? '1' : '0.3';
            });
        };
    });

    feedbackSubmit.onclick = async () => {
        const text = feedbackInput.value.trim();
        if (!text) return;

        feedbackSubmit.disabled = true;
        feedbackSubmit.textContent = 'Sending...';

        try {
            const token = localStorage.getItem('ai_ticket_token');
            const resp = await fetch('/api/ai/feedback', {
                method: 'POST',
                headers: { 
                    'Content-Type': 'application/json',
                    'Authorization': token ? `Bearer ${token}` : ''
                },
                body: JSON.stringify({ feedback: text, rating: selectedRating })
            });
            
            feedbackArea.classList.add('hidden');
            inputContainer.classList.remove('hidden');
            
            const msg = document.createElement('div');
            msg.className = 'bot-msg ai';
            msg.textContent = "Thank you for your feedback! I've shared it with the team. ✨";
            messages.appendChild(msg);
            messages.scrollTop = messages.scrollHeight;
            
            feedbackInput.value = '';
            selectedRating = 0;
            document.querySelectorAll('.star').forEach(s => s.style.opacity = '1');
        } catch (err) {
            alert('Could not send feedback. Please try again.');
        } finally {
            feedbackSubmit.disabled = false;
            feedbackSubmit.textContent = 'Submit';
        }
    };

})();
