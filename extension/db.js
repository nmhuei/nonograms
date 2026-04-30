export const db = {
    name: 'NonogramDB',
    version: 1,

    open() {
        return new Promise((resolve, reject) => {
            const request = indexedDB.open(this.name, this.version);
            request.onupgradeneeded = (e) => {
                const db = e.target.result;
                if (!db.objectStoreNames.contains('puzzles')) {
                    const store = db.createObjectStore('puzzles', { keyPath: 'id' });
                    store.createIndex('date', 'date', { unique: false });
                }
            };
            request.onsuccess = () => resolve(request.result);
            request.onerror = () => reject(request.error);
        });
    },

    async savePuzzle(puzzle) {
        const database = await this.open();
        return new Promise((resolve, reject) => {
            const transaction = database.transaction('puzzles', 'readwrite');
            const store = transaction.objectStore('puzzles');
            const data = {
                ...puzzle,
                date: new Date().toISOString()
            };
            const request = store.put(data);
            request.onsuccess = () => resolve();
            request.onerror = () => reject(request.error);
        });
    },

    async getAllPuzzles() {
        const database = await this.open();
        return new Promise((resolve, reject) => {
            const transaction = database.transaction('puzzles', 'readonly');
            const store = transaction.objectStore('puzzles');
            const index = store.index('date');
            const request = index.getAll();
            request.onsuccess = () => resolve(request.result.reverse());
            request.onerror = () => reject(request.error);
        });
    }
};
