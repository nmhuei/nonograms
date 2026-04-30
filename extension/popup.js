import { db } from './db.js';

document.addEventListener('DOMContentLoaded', async () => {
    const solveBtn = document.getElementById('solveBtn');
    const statusEl = document.getElementById('status');
    const loader = document.getElementById('loader');
    
    // Tabs
    const tabSolver = document.getElementById('tab-solver');
    const tabHistory = document.getElementById('tab-history');
    const sectionSolver = document.getElementById('section-solver');
    const sectionHistory = document.getElementById('section-history');
    const historyList = document.getElementById('historyList');

    tabSolver.addEventListener('click', () => switchTab('solver'));
    tabHistory.addEventListener('click', () => switchTab('history'));

    function switchTab(tab) {
        if (tab === 'solver') {
            tabSolver.classList.add('active');
            tabHistory.classList.remove('active');
            sectionSolver.classList.add('active');
            sectionHistory.classList.remove('active');
        } else {
            tabHistory.classList.add('active');
            tabSolver.classList.remove('active');
            sectionHistory.classList.add('active');
            sectionSolver.classList.remove('active');
            loadHistory();
        }
    }

    async function loadHistory() {
        historyList.innerHTML = '<div style="text-align:center; padding:20px; color:rgba(255,255,255,0.5)">Loading history...</div>';
        try {
            const puzzles = await db.getAllPuzzles();
            if (puzzles.length === 0) {
                historyList.innerHTML = '<div style="text-align:center; padding:20px; color:rgba(255,255,255,0.5)">No solved puzzles yet.</div>';
                return;
            }

            historyList.innerHTML = '';
            puzzles.forEach(p => {
                const item = document.createElement('div');
                item.className = 'history-item';
                const date = new Date(p.date).toLocaleDateString();
                item.innerHTML = `
                    <div class="history-title">${p.title}</div>
                    <div class="history-meta">
                        <span>ID: ${p.id}</span>
                        <span>${date}</span>
                    </div>
                `;
                historyList.appendChild(item);
            });
        } catch (err) {
            historyList.innerHTML = `<div style="color:#ef4444; font-size:0.8rem">Error loading history: ${err.message}</div>`;
        }
    }

    solveBtn.addEventListener('click', async () => {
        const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
        
        if (!tab || !tab.url.includes('nonograms.org')) {
            statusEl.innerText = "Please open a puzzle on nonograms.org";
            return;
        }

        try {
            statusEl.innerText = "Initializing...";
            solveBtn.disabled = true;
            loader.style.display = 'inline-block';
            loader.classList.add('pulse');

            await ensureContentScript(tab.id);

            // 1. Extract data
            statusEl.innerText = "Extracting clues...";
            const data = await chrome.tabs.sendMessage(tab.id, { action: "extract" });
            if (!data) throw new Error("Failed to extract clues from page.");
            if (data.error) throw new Error(data.error);

            // 2. Solve in background
            statusEl.innerText = "Solving puzzle...";
            const solveResponse = await chrome.runtime.sendMessage({ 
                action: "solve_internal", 
                id: data.id,
                title: data.title,
                rows: data.rows,
                columns: data.columns 
            });

            if (solveResponse.error) throw new Error(solveResponse.error);
            const solution = solveResponse.solution;

            // 3. Fill the grid
            statusEl.innerText = "Filling grid...";
            await chrome.tabs.sendMessage(tab.id, { action: "fill", solution });

            statusEl.innerText = "Solved successfully! ✨";
        } catch (error) {
            statusEl.innerText = `Error: ${error.message}`;
            console.error(error);
        } finally {
            solveBtn.disabled = false;
            loader.style.display = 'none';
        }
    });

    async function ensureContentScript(tabId) {
        try {
            const resp = await chrome.tabs.sendMessage(tabId, { action: "ping" });
            if (!resp) throw new Error("No response");
        } catch (e) {
            await chrome.scripting.executeScript({
                target: { tabId },
                files: ['content.js']
            });
        }
    }
});
