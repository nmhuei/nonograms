export class NonogramSolver {
    constructor(rows, columns) {
        this.rows = rows;
        this.columns = columns;
        this.height = rows.length;
        this.width = columns.length;
        // Use Int8Array for memory efficiency and performance
        this.grid = new Int8Array(this.height * this.width);
        
        // Cache potential scores for each cell to use in backtracking
        this.cellScores = new Float32Array(this.height * this.width);
        this.calculateCellScores();
    }

    calculateCellScores() {
        const rowWeights = this.rows.map(r => r.reduce((a, b) => a + b, 0) + r.length - 1);
        const colWeights = this.columns.map(c => c.reduce((a, b) => a + b, 0) + c.length - 1);
        for (let r = 0; r < this.height; r++) {
            for (let c = 0; c < this.width; c++) {
                // Score is higher for cells in dense rows/cols
                this.cellScores[r * this.width + c] = rowWeights[r] + colWeights[c];
            }
        }
    }

    get(r, c) { return this.grid[r * this.width + c]; }
    set(r, c, v) { this.grid[r * this.width + c] = v; }

    solve() {
        // Worklist of rows/cols that need checking
        let dirtyRows = new Set(Array.from({length: this.height}, (_, i) => i));
        let dirtyCols = new Set(Array.from({length: this.width}, (_, i) => i));

        while (dirtyRows.size > 0 || dirtyCols.size > 0) {
            if (dirtyRows.size > 0) {
                const rowsToProcess = Array.from(dirtyRows);
                dirtyRows.clear();
                for (const r of rowsToProcess) {
                    const res = this.solveLine(r, true);
                    if (res === null) return null; // Contradiction
                    if (res.length > 0) {
                        for (const c of res) dirtyCols.add(c);
                    }
                }
            }

            if (dirtyCols.size > 0) {
                const colsToProcess = Array.from(dirtyCols);
                dirtyCols.clear();
                for (const c of colsToProcess) {
                    const res = this.solveLine(c, false);
                    if (res === null) return null; // Contradiction
                    if (res.length > 0) {
                        for (const r of res) dirtyRows.add(r);
                    }
                }
            }
        }

        if (this.isFinished()) return this.getFormattedGrid();
        return this.backtrack();
    }

    solveLine(index, isRow) {
        const len = isRow ? this.width : this.height;
        const line = new Int8Array(len);
        for (let i = 0; i < len; i++) {
            line[i] = isRow ? this.get(index, i) : this.get(i, index);
        }

        const hints = isRow ? this.rows[index] : this.columns[index];
        const res = this.getDP(line, hints);
        if (!res) return null;

        const changedIndices = [];
        const { newLine } = res;
        for (let i = 0; i < len; i++) {
            if (line[i] === 0 && newLine[i] !== 0) {
                if (isRow) this.set(index, i, newLine[i]);
                else this.set(i, index, newLine[i]);
                changedIndices.push(i);
            }
        }
        return changedIndices;
    }

    getDP(line, hints) {
        const n = line.length;
        const m = hints.length;
        
        // DP table using Uint8Array to minimize allocation cost
        const dp = new Uint8Array((n + 1) * (m + 1));
        const getIdx = (i, j) => i * (m + 1) + j;

        dp[getIdx(0, 0)] = 1;
        for (let i = 1; i <= n; i++) {
            for (let j = 0; j <= m; j++) {
                // Try white
                if (line[i - 1] !== 1 && dp[getIdx(i - 1, j)]) {
                    dp[getIdx(i, j)] = 1;
                }
                // Try black block
                if (j > 0) {
                    const hLen = hints[j - 1];
                    if (i >= hLen) {
                        let canPlace = true;
                        for (let k = i - hLen; k < i; k++) {
                            if (line[k] === -1) { canPlace = false; break; }
                        }
                        if (canPlace) {
                            if (i === hLen && j === 1) {
                                dp[getIdx(i, j)] = 1;
                            } else if (i > hLen && line[i - hLen - 1] !== 1 && dp[getIdx(i - hLen - 1, j - 1)]) {
                                dp[getIdx(i, j)] = 1;
                            }
                        }
                    }
                }
            }
        }

        if (!dp[getIdx(n, m)]) return null;

        const canBeBlack = new Uint8Array(n);
        const canBeWhite = new Uint8Array(n);
        const suffix = new Uint8Array((n + 1) * (m + 1));
        suffix[getIdx(n, m)] = 1;

        for (let i = n - 1; i >= 0; i--) {
            for (let j = 0; j <= m; j++) {
                if (line[i] !== 1 && suffix[getIdx(i + 1, j)] && dp[getIdx(i, j)]) {
                    suffix[getIdx(i, j)] = 1;
                    canBeWhite[i] = 1;
                }
                if (j < m) {
                    const hLen = hints[j];
                    if (i + hLen <= n) {
                        let canPlace = true;
                        for (let k = i; k < i + hLen; k++) {
                            if (line[k] === -1) { canPlace = false; break; }
                        }
                        if (canPlace) {
                            const next = i + hLen;
                            if (next === n && j === m - 1 && dp[getIdx(i, j)]) {
                                suffix[getIdx(i, j)] = 1;
                                for (let k = i; k < next; k++) canBeBlack[k] = 1;
                            } else if (next < n && line[next] !== 1 && suffix[getIdx(next + 1, j + 1)] && dp[getIdx(i, j)]) {
                                suffix[getIdx(i, j)] = 1;
                                for (let k = i; k < next; k++) canBeBlack[k] = 1;
                            }
                        }
                    }
                }
            }
        }

        const newLine = new Int8Array(n);
        for (let i = 0; i < n; i++) {
            if (canBeBlack[i] && !canBeWhite[i]) newLine[i] = 1;
            else if (!canBeBlack[i] && canBeWhite[i]) newLine[i] = -1;
        }
        return { newLine };
    }

    isFinished() {
        return !this.grid.includes(0);
    }

    getFormattedGrid() {
        const result = [];
        for (let r = 0; r < this.height; r++) {
            result.push(Array.from(this.grid.slice(r * this.width, (r + 1) * this.width)));
        }
        return result;
    }

    backtrack() {
        let bestIdx = -1;
        let maxScore = -1;

        for (let i = 0; i < this.grid.length; i++) {
            if (this.grid[i] === 0) {
                if (this.cellScores[i] > maxScore) {
                    maxScore = this.cellScores[i];
                    bestIdx = i;
                }
            }
        }

        if (bestIdx === -1) return null;

        for (const val of [1, -1]) {
            const backup = new Int8Array(this.grid);
            this.grid[bestIdx] = val;
            const res = this.solve();
            if (res) return res;
            this.grid = backup;
        }

        return null;
    }
}
