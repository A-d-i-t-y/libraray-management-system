(function () {
    if (!requireAuth('AUTHOR')) return;
    setupLogoutButton();

    let editingBookId = null;
    let deletingBookId = null;

    async function loadDashboard() {
        const response = await apiFetch('/dashboard/');
        if (!response.ok) { showToast('Failed to load dashboard.', 'error'); return; }
        const data = await response.json();
        document.getElementById('stat-total-books').textContent = data.total_books;
        document.getElementById('stat-total-copies').textContent = data.total_copies;
        document.getElementById('stat-available-copies').textContent = data.available_copies;
        document.getElementById('stat-borrowed-copies').textContent = data.borrowed_copies;
        renderActivity(data.recent_borrowing_activity);
    }

    function renderActivity(records) {
        const table = document.getElementById('activity-table');
        const tbody = document.getElementById('activity-tbody');
        const empty = document.getElementById('activity-empty');
        tbody.innerHTML = '';

        if (!records || records.length === 0) {
            table.classList.add('hidden');
            empty.classList.remove('hidden');
            return;
        }
        empty.classList.add('hidden');
        table.classList.remove('hidden');

        records.forEach(r => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>${escapeHtml(r.book_title)}</td>
                <td>${escapeHtml(r.member_name)}</td>
                <td>${formatDate(r.borrowed_date)}</td>
                <td>${formatDate(r.due_date)}</td>
                <td><span class="badge badge-${r.status.toLowerCase()}">${r.status}</span></td>
            `;
            tbody.appendChild(tr);
        });
    }

    async function loadBooks() {
        const loading = document.getElementById('books-loading');
        const empty = document.getElementById('books-empty');
        const table = document.getElementById('books-table');
        loading.classList.remove('hidden');
        empty.classList.add('hidden');
        table.classList.add('hidden');

        try {
            let allBooks = [];
            let page = 1;
            let hasNext = true;
            while (hasNext) {
                const response = await apiFetch(`/books/?ordering=-created_at&page=${page}`);
                if (!response.ok) throw new Error('Failed to load books');
                const data = await response.json();
                allBooks = allBooks.concat(data.results);
                hasNext = !!data.next;
                page += 1;
            }
            renderBooks(allBooks);
        } catch (e) {
            showToast('Failed to load your books.', 'error');
        } finally {
            loading.classList.add('hidden');
        }
    }

    function renderBooks(books) {
        const table = document.getElementById('books-table');
        const tbody = document.getElementById('books-tbody');
        const empty = document.getElementById('books-empty');
        tbody.innerHTML = '';

        if (!books || books.length === 0) {
            table.classList.add('hidden');
            empty.classList.remove('hidden');
            return;
        }
        empty.classList.add('hidden');
        table.classList.remove('hidden');

        books.forEach(b => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>${escapeHtml(b.title)}</td>
                <td>${escapeHtml(b.isbn)}</td>
                <td>${escapeHtml(b.category || '—')}</td>
                <td>${b.total_copies}</td>
                <td>${b.available_copies}</td>
                <td>${b.borrowed_copies}</td>
                <td>
                    <button class="btn btn-outline btn-sm" data-edit="${b.id}">Edit</button>
                    <button class="btn btn-danger btn-sm" data-delete="${b.id}">Delete</button>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll('[data-edit]').forEach(btn => {
            btn.addEventListener('click', () => openEditModal(books.find(b => b.id === Number(btn.dataset.edit))));
        });
        tbody.querySelectorAll('[data-delete]').forEach(btn => {
            btn.addEventListener('click', () => openConfirmModal(Number(btn.dataset.delete)));
        });
    }

    function escapeHtml(str) {
        if (str == null) return '';
        return String(str).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    }

    // ---- Add/Edit modal ----
    const bookModalOverlay = document.getElementById('book-modal-overlay');
    const bookForm = document.getElementById('book-form');
    const bookFormError = document.getElementById('book-form-error');

    function openAddModal() {
        editingBookId = null;
        document.getElementById('book-modal-title').textContent = 'Add Book';
        bookForm.reset();
        bookFormError.classList.add('hidden');
        bookModalOverlay.classList.remove('hidden');
    }

    function openEditModal(book) {
        if (!book) return;
        editingBookId = book.id;
        document.getElementById('book-modal-title').textContent = 'Edit Book';
        document.getElementById('book-title').value = book.title;
        document.getElementById('book-isbn').value = book.isbn;
        document.getElementById('book-category').value = book.category || '';
        document.getElementById('book-total-copies').value = book.total_copies;
        bookFormError.classList.add('hidden');
        bookModalOverlay.classList.remove('hidden');
    }

    function closeBookModal() { bookModalOverlay.classList.add('hidden'); }

    document.getElementById('add-book-btn').addEventListener('click', openAddModal);
    document.getElementById('book-modal-close').addEventListener('click', closeBookModal);
    document.getElementById('book-cancel-btn').addEventListener('click', closeBookModal);

    bookForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        bookFormError.classList.add('hidden');
        const payload = {
            title: document.getElementById('book-title').value.trim(),
            isbn: document.getElementById('book-isbn').value.trim(),
            category: document.getElementById('book-category').value.trim(),
            total_copies: Number(document.getElementById('book-total-copies').value),
        };

        const isEdit = !!editingBookId;
        const url = isEdit ? `/books/${editingBookId}/` : '/books/';
        const method = isEdit ? 'PATCH' : 'POST';

        const response = await apiFetch(url, { method, body: JSON.stringify(payload) });
        if (!response.ok) {
            bookFormError.textContent = await parseErrorMessage(response);
            bookFormError.classList.remove('hidden');
            return;
        }

        showToast(isEdit ? 'Book updated successfully.' : 'Book created successfully.', 'success');
        closeBookModal();
        loadBooks();
        loadDashboard();
    });

    // ---- Delete confirm modal ----
    const confirmOverlay = document.getElementById('confirm-modal-overlay');
    function openConfirmModal(bookId) {
        deletingBookId = bookId;
        confirmOverlay.classList.remove('hidden');
    }
    document.getElementById('confirm-cancel-btn').addEventListener('click', () => confirmOverlay.classList.add('hidden'));
    document.getElementById('confirm-delete-btn').addEventListener('click', async () => {
        if (!deletingBookId) return;
        const response = await apiFetch(`/books/${deletingBookId}/`, { method: 'DELETE' });
        confirmOverlay.classList.add('hidden');
        if (response.ok || response.status === 204) {
            showToast('Book deleted.', 'success');
            loadBooks();
            loadDashboard();
        } else {
            showToast(await parseErrorMessage(response), 'error');
        }
    });

    loadDashboard();
    loadBooks();
})();
