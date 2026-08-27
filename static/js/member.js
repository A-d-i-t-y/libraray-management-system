(function () {
    if (!requireAuth('MEMBER')) return;
    setupLogoutButton();

    const state = {
        page: 1,
        search: '',
        category: '',
        author: '',
        selectedBook: null,
    };

    function escapeHtml(str) {
        if (str == null) return '';
        return String(str).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    }

    // ---- Tabs ----
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-panel').forEach(p => p.classList.add('hidden'));
            btn.classList.add('active');
            document.getElementById(`tab-${btn.dataset.tab}`).classList.remove('hidden');
            if (btn.dataset.tab === 'borrowed') loadBorrowed();
            if (btn.dataset.tab === 'history') loadHistory();
            if (btn.dataset.tab === 'overdue') loadOverdue();
        });
    });

    // ---- Dashboard stats ----
    async function loadDashboard() {
        const response = await apiFetch('/dashboard/');
        if (!response.ok) { showToast('Failed to load dashboard.', 'error'); return; }
        const data = await response.json();
        document.getElementById('stat-currently-borrowed').textContent = data.currently_borrowed;
        document.getElementById('stat-overdue').textContent = data.overdue_books;
        document.getElementById('stat-total-borrowed').textContent = data.total_borrowed;
        document.getElementById('stat-returned').textContent = data.returned_books;
    }

    // ---- Author filter dropdown ----
    async function loadAuthorFilter() {
        const select = document.getElementById('author-filter');
        let page = 1, hasNext = true, authors = [];
        while (hasNext) {
            const response = await apiFetch(`/authors/?page=${page}`);
            if (!response.ok) break;
            const data = await response.json();
            authors = authors.concat(data.results);
            hasNext = !!data.next;
            page += 1;
        }
        authors.forEach(a => {
            const opt = document.createElement('option');
            opt.value = a.id;
            opt.textContent = a.name;
            select.appendChild(opt);
        });
    }

    // ---- Browse books ----
    async function loadBooks() {
        const loading = document.getElementById('books-loading');
        const empty = document.getElementById('books-empty');
        const grid = document.getElementById('books-grid');
        loading.classList.remove('hidden');
        empty.classList.add('hidden');
        grid.innerHTML = '';

        const params = new URLSearchParams();
        params.set('page', state.page);
        if (state.search) params.set('search', state.search);
        if (state.category) params.set('category', state.category);
        if (state.author) params.set('author', state.author);

        try {
            const response = await apiFetch(`/books/?${params.toString()}`);
            if (!response.ok) throw new Error('Failed to load books');
            const data = await response.json();
            renderBooks(data.results);
            renderPagination(data.count, state.page);
            if (data.results.length === 0) empty.classList.remove('hidden');
        } catch (e) {
            showToast('Failed to load books.', 'error');
        } finally {
            loading.classList.add('hidden');
        }
    }

    function renderBooks(books) {
        const grid = document.getElementById('books-grid');
        grid.innerHTML = '';
        books.forEach(b => {
            const card = document.createElement('div');
            card.className = 'book-card';
            const available = b.available_copies > 0;
            card.innerHTML = `
                <h3>${escapeHtml(b.title)}</h3>
                <div class="book-meta">by ${escapeHtml(b.author_name)}</div>
                <div class="book-meta">${escapeHtml(b.category || 'General')} • ISBN ${escapeHtml(b.isbn)}</div>
                <div class="copies-tag ${available ? 'available' : 'unavailable'}">
                    ${available ? `${b.available_copies} of ${b.total_copies} available` : 'No copies available'}
                </div>
                <div class="book-actions">
                    <button class="btn btn-outline btn-sm" data-detail="${b.id}">Details</button>
                    <button class="btn btn-primary btn-sm" data-borrow="${b.id}" ${available ? '' : 'disabled'}>Borrow</button>
                </div>
            `;
            grid.appendChild(card);
        });

        grid.querySelectorAll('[data-detail]').forEach(btn => {
            btn.addEventListener('click', () => openDetail(books.find(b => b.id === Number(btn.dataset.detail))));
        });
        grid.querySelectorAll('[data-borrow]').forEach(btn => {
            btn.addEventListener('click', () => borrowBook(Number(btn.dataset.borrow)));
        });
    }

    function renderPagination(count, page) {
        const container = document.getElementById('pagination');
        container.innerHTML = '';
        const pageSize = 10;
        const totalPages = Math.max(1, Math.ceil(count / pageSize));
        if (totalPages <= 1) return;

        const prevBtn = document.createElement('button');
        prevBtn.textContent = 'Prev';
        prevBtn.disabled = page <= 1;
        prevBtn.addEventListener('click', () => { state.page -= 1; loadBooks(); });
        container.appendChild(prevBtn);

        for (let p = 1; p <= totalPages; p++) {
            const btn = document.createElement('button');
            btn.textContent = p;
            if (p === page) btn.classList.add('active');
            btn.addEventListener('click', () => { state.page = p; loadBooks(); });
            container.appendChild(btn);
        }

        const nextBtn = document.createElement('button');
        nextBtn.textContent = 'Next';
        nextBtn.disabled = page >= totalPages;
        nextBtn.addEventListener('click', () => { state.page += 1; loadBooks(); });
        container.appendChild(nextBtn);
    }

    document.getElementById('search-input').addEventListener('input', debounce(() => {
        state.search = document.getElementById('search-input').value.trim();
        state.page = 1;
        loadBooks();
    }, 400));
    document.getElementById('category-filter').addEventListener('input', debounce(() => {
        state.category = document.getElementById('category-filter').value.trim();
        state.page = 1;
        loadBooks();
    }, 400));
    document.getElementById('author-filter').addEventListener('change', () => {
        state.author = document.getElementById('author-filter').value;
        state.page = 1;
        loadBooks();
    });
    document.getElementById('filter-clear-btn').addEventListener('click', () => {
        state.search = ''; state.category = ''; state.author = ''; state.page = 1;
        document.getElementById('search-input').value = '';
        document.getElementById('category-filter').value = '';
        document.getElementById('author-filter').value = '';
        loadBooks();
    });

    function debounce(fn, delay) {
        let timer;
        return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), delay); };
    }

    // ---- Book detail modal ----
    const detailOverlay = document.getElementById('book-detail-overlay');
    function openDetail(book) {
        if (!book) return;
        state.selectedBook = book;
        document.getElementById('detail-title').textContent = book.title;
        document.getElementById('detail-body').innerHTML = `
            <p><strong>Author:</strong> ${escapeHtml(book.author_name)}</p>
            <p><strong>Category:</strong> ${escapeHtml(book.category || 'General')}</p>
            <p><strong>ISBN:</strong> ${escapeHtml(book.isbn)}</p>
            <p><strong>Availability:</strong> ${book.available_copies} of ${book.total_copies} copies available</p>
        `;
        const borrowBtn = document.getElementById('detail-borrow-btn');
        borrowBtn.disabled = book.available_copies <= 0;
        detailOverlay.classList.remove('hidden');
    }
    document.getElementById('detail-close').addEventListener('click', () => detailOverlay.classList.add('hidden'));
    document.getElementById('detail-borrow-btn').addEventListener('click', async () => {
        if (!state.selectedBook) return;
        await borrowBook(state.selectedBook.id);
        detailOverlay.classList.add('hidden');
    });

    // ---- Borrow / return ----
    async function borrowBook(bookId) {
        const response = await apiFetch('/borrow/', { method: 'POST', body: JSON.stringify({ book: bookId }) });
        if (!response.ok) {
            showToast(await parseErrorMessage(response), 'error');
            return;
        }
        showToast('Book borrowed successfully!', 'success');
        loadBooks();
        loadDashboard();
    }

    async function returnBook(recordId) {
        const response = await apiFetch(`/borrow/${recordId}/return/`, { method: 'POST' });
        if (!response.ok) {
            showToast(await parseErrorMessage(response), 'error');
            return;
        }
        showToast('Book returned successfully!', 'success');
        loadBorrowed();
        loadOverdue();
        loadDashboard();
        loadBooks();
    }

    // ---- Currently borrowed / history / overdue ----
    async function loadMyMemberId() {
        let id = AuthStore.getProfileId();
        if (id) return id;
        const response = await apiFetch('/auth/me/');
        if (response.ok) {
            const me = await response.json();
            id = me.id;
        }
        return id;
    }

    async function fetchAllPages(path) {
        let results = [];
        let page = 1, hasNext = true;
        while (hasNext) {
            const response = await apiFetch(`${path}${path.includes('?') ? '&' : '?'}page=${page}`);
            if (!response.ok) break;
            const data = await response.json();
            results = results.concat(data.results);
            hasNext = !!data.next;
            page += 1;
        }
        return results;
    }

    async function loadBorrowed() {
        const memberId = AuthStore.getProfileId();
        const records = (await fetchAllPages(`/members/${memberId}/borrow-history/`))
            .filter(r => r.status === 'BORROWED');
        renderRecordsTable('borrowed', records, true);
    }

    async function loadHistory() {
        const memberId = AuthStore.getProfileId();
        const records = await fetchAllPages(`/members/${memberId}/borrow-history/`);
        const table = document.getElementById('history-table');
        const tbody = document.getElementById('history-tbody');
        const empty = document.getElementById('history-empty');
        tbody.innerHTML = '';
        if (!records.length) { table.classList.add('hidden'); empty.classList.remove('hidden'); return; }
        empty.classList.add('hidden');
        table.classList.remove('hidden');
        records.forEach(r => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>${escapeHtml(r.book_title)}</td>
                <td>${formatDate(r.borrowed_date)}</td>
                <td>${formatDate(r.due_date)}</td>
                <td>${formatDate(r.returned_date)}</td>
                <td><span class="badge badge-${r.status.toLowerCase()}">${r.status}</span></td>
            `;
            tbody.appendChild(tr);
        });
    }

    async function loadOverdue() {
        const records = await fetchAllPages('/borrow/overdue/');
        renderRecordsTable('overdue', records, true);
    }

    function renderRecordsTable(prefix, records, showReturn) {
        const table = document.getElementById(`${prefix}-table`);
        const tbody = document.getElementById(`${prefix}-tbody`);
        const empty = document.getElementById(`${prefix}-empty`);
        tbody.innerHTML = '';
        if (!records.length) { table.classList.add('hidden'); empty.classList.remove('hidden'); return; }
        empty.classList.add('hidden');
        table.classList.remove('hidden');

        records.forEach(r => {
            const tr = document.createElement('tr');
            const statusCell = prefix === 'borrowed'
                ? `<td><span class="badge badge-${r.status.toLowerCase()}">${r.status}</span></td>`
                : '';
            tr.innerHTML = `
                <td>${escapeHtml(r.book_title)}</td>
                <td>${formatDate(r.borrowed_date)}</td>
                <td>${formatDate(r.due_date)}</td>
                ${statusCell}
                <td><button class="btn btn-primary btn-sm" data-return="${r.id}">Return</button></td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll('[data-return]').forEach(btn => {
            btn.addEventListener('click', () => returnBook(Number(btn.dataset.return)));
        });
    }

    loadDashboard();
    loadAuthorFilter();
    loadBooks();
})();
