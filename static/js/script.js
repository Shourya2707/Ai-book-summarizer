document.addEventListener('DOMContentLoaded', loadHistory);

async function loadHistory() {
    try {
        const response = await fetch('/api/history');
        if (response.ok) {
            const history = await response.json();
            const historyList = document.getElementById('historyList');
            if(!historyList) return;
            historyList.innerHTML = '';
            
            if (history.length === 0) {
                historyList.innerHTML = '<p style="color: var(--muted); font-size: 0.9rem;">No summaries yet.</p>';
                return;
            }
            
            history.forEach(item => {
                const date = new Date(item.created_at).toLocaleDateString();
                const div = document.createElement('div');
                div.className = 'history-item';
                div.onclick = () => loadSummary(item.id);
                div.innerHTML = `
                    <div class="history-title">${item.book_title}</div>
                    <div class="history-meta">
                        <span>${item.author}</span>
                        <span>${date}</span>
                    </div>
                `;
                historyList.appendChild(div);
            });
        }
    } catch (err) {
        console.error('Failed to load history:', err);
    }
}

async function loadSummary(id) {
    const summary = document.getElementById('summary');
    const error = document.getElementById('error');
    const loading = document.getElementById('loading');
    
    loading.style.display = 'flex';
    summary.textContent = '';
    error.style.display = 'none';
    
    // Scroll to top
    window.scrollTo({ top: 0, behavior: 'smooth' });
    
    try {
        const response = await fetch(`/api/history/${id}`);
        const data = await response.json();
        
        if (response.ok) {
            summary.textContent = data.summary;
            document.getElementById('bookName').value = data.book_title;
            document.getElementById('authorName').value = data.author;
        } else {
            error.textContent = `Error: ${data.error || 'Unknown error occurred'}`;
            error.style.display = 'block';
        }
    } catch (err) {
        console.error('Error:', err);
        error.textContent = 'Error: Could not fetch summary.';
        error.style.display = 'block';
    } finally {
        loading.style.display = 'none';
    }
}

document.getElementById('summaryForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const bookName = document.getElementById('bookName').value;
    const authorName = document.getElementById('authorName').value;
    const loading = document.getElementById('loading');
    const summary = document.getElementById('summary');
    const error = document.getElementById('error');
    const button = e.currentTarget.querySelector('button');
    const buttonText = button.querySelector('span');
    
    loading.style.display = 'flex';
    summary.textContent = '';
    error.style.display = 'none';
    button.disabled = true;
    buttonText.textContent = 'Creating Summary...';
    
    try {
        console.log('Sending request with:', { bookName, authorName });
        
        // Changed to relative path
        const response = await fetch('/api/summarize', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                bookTitle: bookName,
                author: authorName
            })
        });
        
        console.log('Response status:', response.status);
        const data = await response.json();
        console.log('Response data:', data);
        
        if (response.ok) {
            if (data.summary) {
                summary.textContent = data.summary;
                loadHistory();
            } else {
                error.textContent = 'No summary received from the server';
                error.style.display = 'block';
            }
        } else {
            error.textContent = `Error: ${data.error || 'Unknown error occurred'}`;
            error.style.display = 'block';
        }
    } catch (err) {
        console.error('Error:', err);
        const errorDiv = document.getElementById('error');
        errorDiv.textContent = 'Error: Could not connect to the server. Please make sure the Python server is running.';
        errorDiv.style.display = 'block';
    } finally {
        loading.style.display = 'none';
        button.disabled = false;
        buttonText.textContent = 'Generate Summary';
    }
});
