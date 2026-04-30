/**
 * Content script for nonograms.org
 */

function extractClues() {
    console.log("Extracting clues...");
    
    let rowCount = 0;
    while (document.querySelector(`[id$="_${rowCount}"][id^="nmh"]`)) {
        rowCount++;
    }
    
    let colCount = 0;
    while (document.querySelector(`[id^="nmv${colCount}_"]`)) {
        colCount++;
    }

    if (rowCount === 0 || colCount === 0) {
        console.error("Could not detect dimensions.");
        return null;
    }

    const rows = [];
    for (let r = 0; r < rowCount; r++) {
        const row = [];
        let i = 0;
        while (true) {
            const el = document.getElementById(`nmh${i}_${r}`);
            if (!el) break;
            const val = parseInt(el.innerText);
            if (!isNaN(val)) row.push(val);
            i++;
        }
        rows.push(row);
    }

    const columns = [];
    for (let c = 0; c < colCount; c++) {
        const col = [];
        let i = 0;
        while (true) {
            const el = document.getElementById(`nmv${c}_${i}`);
            if (!el) break;
            const val = parseInt(el.innerText);
            if (!isNaN(val)) col.push(val);
            i++;
        }
        columns.push(col);
    }

    const idMatch = window.location.href.match(/\/i\/(\d+)/);
    const id = idMatch ? idMatch[1] : "unknown";
    const title = document.querySelector('h1')?.innerText || `Nonogram ${id}`;

    return { id, title, rows, columns };
}

async function sleep(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

async function fillGrid(solution) {
    console.log("Filling grid...");
    const rowCount = solution.length;
    const colCount = solution[0].length;

    for (let r = 0; r < rowCount; r++) {
        for (let c = 0; c < colCount; c++) {
            const cellId = `nmf${c}_${r}`;
            const cell = document.getElementById(cellId);
            if (!cell) continue;

            const targetState = solution[r][c];
            const isBlack = cell.classList.contains('nmcd');
            const isCross = cell.classList.contains('nmce');

            if (targetState === 1 && !isBlack) {
                cell.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, button: 0 }));
                cell.dispatchEvent(new MouseEvent('mouseup', { bubbles: true, button: 0 }));
            } else if (targetState === -1 && !isCross) {
                cell.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, button: 2 }));
                cell.dispatchEvent(new MouseEvent('mouseup', { bubbles: true, button: 2 }));
            }
            
            if ((r * colCount + c) % 50 === 0) await sleep(1);
        }
    }
    console.log("Grid filling complete.");
}

chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
    if (request.action === "ping") {
        sendResponse({ status: "ok" });
    } else if (request.action === "extract") {
        const data = extractClues();
        sendResponse(data);
    } else if (request.action === "fill") {
        fillGrid(request.solution).then(() => sendResponse({ status: "done" }));
        return true;
    }
});
