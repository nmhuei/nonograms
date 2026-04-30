import { NonogramSolver } from './solver.js';
import { db } from './db.js';

chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
    if (request.action === "solve_internal") {
        try {
            if (!request.rows || !request.columns) {
                sendResponse({ error: "Missing clues in request." });
                return true;
            }

            const solver = new NonogramSolver(request.rows, request.columns);
            const solution = solver.solve();
            
            if (!solution) {
                sendResponse({ error: "Solver failed to find a valid solution." });
                return true;
            }

            // Save to DB
            const puzzleData = {
                id: request.id || Date.now().toString(),
                title: request.title || "Unknown Nonogram",
                rows: request.rows,
                columns: request.columns,
                solution: solution
            };

            db.savePuzzle(puzzleData)
                .then(() => {
                    sendResponse({ solution: solution });
                })
                .catch(err => {
                    console.error("Error saving to DB:", err);
                    sendResponse({ solution: solution }); 
                });

            return true; 
        } catch (error) {
            console.error("Solver Error:", error);
            sendResponse({ error: error.message });
            return true;
        }
    }
    return true;
});
