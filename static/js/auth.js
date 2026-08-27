/* Shared auth/API helper utilities used by every page. */

const API_BASE = '/api';

const AuthStore = {
    getAccess() { return localStorage.getItem('lms_access'); },
    getRefresh() { return localStorage.getItem('lms_refresh'); },
    getRole() { return localStorage.getItem('lms_role'); },
    getName() { return localStorage.getItem('lms_name'); },
    getProfileId() { return localStorage.getItem('lms_profile_id'); },
    save({ access, refresh, role, name, profileId }) {
        localStorage.setItem('lms_access', access);
        if (refresh) localStorage.setItem('lms_refresh', refresh);
        if (role) localStorage.setItem('lms_role', role);
        if (name) localStorage.setItem('lms_name', name);
        if (profileId) localStorage.setItem('lms_profile_id', profileId);
    },
    setAccess(access) { localStorage.setItem('lms_access', access); },
    clear() {
        ['lms_access', 'lms_refresh', 'lms_role', 'lms_name', 'lms_profile_id'].forEach(k => localStorage.removeItem(k));
    },
    isLoggedIn() { return !!this.getAccess(); },
};

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    if (!container) return;
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 3500);
}

/**
 * Wraps fetch() with the JWT access token, and transparently refreshes
 * the token once on a 401 before retrying.
 */
async function apiFetch(path, options = {}, retry = true) {
    const headers = Object.assign({}, options.headers || {});
    const access = AuthStore.getAccess();
    if (access) headers['Authorization'] = `Bearer ${access}`;
    if (options.body && !(options.body instanceof FormData)) {
        headers['Content-Type'] = 'application/json';
    }

    const response = await fetch(`${API_BASE}${path}`, Object.assign({}, options, { headers }));

    if (response.status === 401 && retry && AuthStore.getRefresh()) {
        const refreshed = await refreshAccessToken();
        if (refreshed) {
            return apiFetch(path, options, false);
        }
    }

    return response;
}

async function refreshAccessToken() {
    try {
        const response = await fetch(`${API_BASE}/auth/token/refresh/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh: AuthStore.getRefresh() }),
        });
        if (!response.ok) return false;
        const data = await response.json();
        AuthStore.setAccess(data.access);
        return true;
    } catch (e) {
        return false;
    }
}

function requireAuth(expectedRole) {
    if (!AuthStore.isLoggedIn()) {
        window.location.href = '/login/';
        return false;
    }
    if (expectedRole && AuthStore.getRole() !== expectedRole) {
        window.location.href = AuthStore.getRole() === 'AUTHOR' ? '/author/dashboard/' : '/member/dashboard/';
        return false;
    }
    return true;
}

function logout() {
    AuthStore.clear();
    window.location.href = '/login/';
}

function setupLogoutButton() {
    const btn = document.getElementById('logout-btn');
    if (btn) btn.addEventListener('click', logout);
    const nameEl = document.getElementById('user-name');
    if (nameEl) nameEl.textContent = AuthStore.getName() || '';
}

function formatDate(value) {
    if (!value) return '—';
    const d = new Date(value);
    return d.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
}

async function parseErrorMessage(response) {
    try {
        const data = await response.json();
        if (data.detail) return data.detail;
        if (typeof data === 'object') {
            const firstKey = Object.keys(data)[0];
            const val = data[firstKey];
            return Array.isArray(val) ? `${firstKey}: ${val[0]}` : String(val);
        }
        return 'Something went wrong.';
    } catch (e) {
        return 'Something went wrong.';
    }
}
