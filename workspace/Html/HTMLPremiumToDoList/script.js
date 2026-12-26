/**
 * AetherList - Premium Task Manager JavaScript Engine
 */

document.addEventListener('DOMContentLoaded', () => {
    // State Management
    let tasks = JSON.parse(localStorage.getItem('aether_tasks')) || [
        {
            id: 'task-1',
            title: 'Design high-converting SaaS landing page',
            category: 'Work',
            priority: 'high',
            date: new Date(Date.now() + 86400000).toISOString().split('T')[0],
            time: '14:30',
            description: 'Focus on clean typography, micro-interactions, and clear value proposition.',
            completed: false,
            important: true,
            createdAt: new Date().toISOString()
        },
        {
            id: 'task-2',
            title: 'Morning 5km cardio workout & stretching',
            category: 'Health',
            priority: 'medium',
            date: new Date().toISOString().split('T')[0],
            time: '07:00',
            description: 'Drink at least 500ml water before heading out. Keep steady heart rate.',
            completed: true,
            important: false,
            createdAt: new Date().toISOString()
        },
        {
            id: 'task-3',
            title: 'Review quarterly investment portfolio performance',
            category: 'Finance',
            priority: 'high',
            date: new Date(Date.now() + 172800000).toISOString().split('T')[0],
            time: '18:00',
            description: 'Check index funds, tech stocks, and rebalance if necessary.',
            completed: false,
            important: true,
            createdAt: new Date().toISOString()
        },
        {
            id: 'task-4',
            title: 'Read 2 chapters of "Designing Data-Intensive Applications"',
            category: 'Study',
            priority: 'low',
            date: new Date().toISOString().split('T')[0],
            time: '21:00',
            description: 'Take structured notes on replication and partitioning strategies.',
            completed: false,
            important: false,
            createdAt: new Date().toISOString()
        }
    ];

    let currentFilter = 'all';
    let currentPriorityFilter = 'all';
    let currentSort = 'date';
    let searchQuery = '';
    let soundEnabled = true;

    // DOM Elements
    const taskListEl = document.getElementById('task-list');
    const emptyStateEl = document.getElementById('empty-state');
    const taskModal = document.getElementById('task-modal');
    const taskForm = document.getElementById('task-form');
    const openModalBtn = document.getElementById('open-modal-btn');
    const emptyCreateBtn = document.getElementById('empty-create-btn');
    const closeModalBtn = document.getElementById('close-modal-btn');
    const cancelModalBtn = document.getElementById('cancel-modal-btn');
    const searchInput = document.getElementById('search-input');
    const themeToggleBtn = document.getElementById('theme-toggle-btn');
    const soundToggleBtn = document.getElementById('sound-toggle');
    const clearCompletedBtn = document.getElementById('clear-completed-btn');
    const sortDropdownBtn = document.getElementById('sort-dropdown-btn');
    const sortMenu = document.getElementById('sort-menu');
    const currentSortLabel = document.getElementById('current-sort-label');
    const toastContainer = document.getElementById('toast-container');

    // Stats Elements
    const statTotal = document.getElementById('stat-total');
    const statRate = document.getElementById('stat-rate');
    const pendingCountText = document.getElementById('pending-count-text');
    const dynamicGreeting = document.getElementById('dynamic-greeting');
    const storageCount = document.getElementById('storage-count');
    const storageProgress = document.getElementById('storage-progress');

    // Badge Elements
    const badgeAll = document.getElementById('badge-all');
    const badgeToday = document.getElementById('badge-today');
    const badgeUpcoming = document.getElementById('badge-upcoming');
    const badgeImportant = document.getElementById('badge-important');
    const badgeCompleted = document.getElementById('badge-completed');

    // Web Audio API Sound Synthesizer
    const playSound = (type) => {
        if (!soundEnabled) return;
        try {
            const AudioContext = window.AudioContext || window.webkitAudioContext;
            if (!AudioContext) return;
            const ctx = new AudioContext();

            const osc = ctx.createOscillator();
            const gain = ctx.createGain();
            osc.connect(gain);
            gain.connect(ctx.destination);

            const now = ctx.currentTime;

            if (type === 'complete') {
                osc.type = 'sine';
                osc.frequency.setValueAtTime(587.33, now); // D5
                osc.frequency.exponentialRampToValueAtTime(880, now + 0.15); // A5
                gain.gain.setValueAtTime(0.15, now);
                gain.gain.exponentialRampToValueAtTime(0.01, now + 0.25);
                osc.start(now);
                osc.stop(now + 0.25);
            } else if (type === 'add') {
                osc.type = 'triangle';
                osc.frequency.setValueAtTime(440, now); // A4
                osc.frequency.exponentialRampToValueAtTime(659.25, now + 0.1); // E5
                gain.gain.setValueAtTime(0.12, now);
                gain.gain.exponentialRampToValueAtTime(0.01, now + 0.2);
                osc.start(now);
                osc.stop(now + 0.2);
            } else if (type === 'delete') {
                osc.type = 'sawtooth';
                osc.frequency.setValueAtTime(220, now);
                osc.frequency.exponentialRampToValueAtTime(110, now + 0.15);
                gain.gain.setValueAtTime(0.1, now);
                gain.gain.exponentialRampToValueAtTime(0.01, now + 0.15);
                osc.start(now);
                osc.stop(now + 0.15);
            }
        } catch (e) {
            console.warn('Audio feedback failed', e);
        }
    };

    // Initialize Theme
    const savedTheme = localStorage.getItem('aether_theme') || 'light';
    document.documentElement.setAttribute('data-theme', savedTheme);
    updateThemeToggleUI(savedTheme);

    themeToggleBtn.addEventListener('click', () => {
        const currentTheme = document.documentElement.getAttribute('data-theme');
        const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('data-theme', newTheme);
        localStorage.setItem('aether_theme', newTheme);
        updateThemeToggleUI(newTheme);
        showToast('Theme Updated', `Switched to ${newTheme} mode`, 'info');
    });

    function updateThemeToggleUI(theme) {
        const icon = themeToggleBtn.querySelector('i');
        const span = themeToggleBtn.querySelector('span');
        if (theme === 'dark') {
            icon.className = 'fa-solid fa-sun';
            span.textContent = 'Light Mode';
        } else {
            icon.className = 'fa-solid fa-moon';
            span.textContent = 'Dark Mode';
        }
    }

    soundToggleBtn.addEventListener('click', () => {
        soundEnabled = !soundEnabled;
        const icon = soundToggleBtn.querySelector('i');
        if (soundEnabled) {
            icon.className = 'fa-solid fa-volume-high';
            showToast('Audio Enabled', 'Sound effects turned on', 'info');
        } else {
            icon.className = 'fa-solid fa-volume-xmark';
            showToast('Audio Muted', 'Sound effects turned off', 'info');
        }
    });

    // Save and Render
    function saveAndRender() {
        localStorage.setItem('aether_tasks', JSON.stringify(tasks));
        render();
    }

    // Toast Notification System
    function showToast(title, message, type = 'success') {
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        
        let iconClass = 'fa-solid fa-circle-check';
        if (type === 'info') iconClass = 'fa-solid fa-circle-info';
        if (type === 'error') iconClass = 'fa-solid fa-triangle-exclamation';

        toast.innerHTML = `
            <i class="${iconClass}"></i>
            <div class="toast-content">
                <span class="toast-title">${title}</span>
                <span class="toast-message">${message}</span>
            </div>
        `;

        toastContainer.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = '0';
            toast.style.transform = 'translateX(50px)';
            toast.style.transition = 'all 0.3s ease';
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    }

    // Modal Handlers
    function openModal(taskToEdit = null) {
        const modalTitle = document.getElementById('modal-title');
        const taskIdInput = document.getElementById('task-id');
        const titleInput = document.getElementById('task-title-input');
        const categoryInput = document.getElementById('task-category-input');
        const priorityInput = document.getElementById('task-priority-input');
        const dateInput = document.getElementById('task-date-input');
        const timeInput = document.getElementById('task-time-input');
        const descInput = document.getElementById('task-desc-input');

        if (taskToEdit) {
            modalTitle.textContent = 'Edit Task';
            taskIdInput.value = taskToEdit.id;
            titleInput.value = taskToEdit.title;
            categoryInput.value = taskToEdit.category;
            priorityInput.value = taskToEdit.priority;
            dateInput.value = taskToEdit.date;
            timeInput.value = taskToEdit.time || '';
            descInput.value = taskToEdit.description || '';
        } else {
            modalTitle.textContent = 'Create New Task';
            taskForm.reset();
            taskIdInput.value = '';
            // Default date to today
            dateInput.value = new Date().toISOString().split('T')[0];
        }

        taskModal.classList.add('show');
        titleInput.focus();
    }

    function closeModal() {
        taskModal.classList.remove('show');
    }

    openModalBtn.addEventListener('click', () => openModal());
    emptyCreateBtn.addEventListener('click', () => openModal());
    closeModalBtn.addEventListener('click', closeModal);
    cancelModalBtn.addEventListener('click', closeModal);
    taskModal.addEventListener('click', (e) => {
        if (e.target === taskModal) closeModal();
    });

    // Form Submit Handler
    taskForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const id = document.getElementById('task-id').value;
        const title = document.getElementById('task-title-input').value.trim();
        const category = document.getElementById('task-category-input').value;
        const priority = document.getElementById('task-priority-input').value;
        const date = document.getElementById('task-date-input').value;
        const time = document.getElementById('task-time-input').value;
        const description = document.getElementById('task-desc-input').value.trim();

        if (!title || !date) return;

        if (id) {
            // Update
            tasks = tasks.map(t => t.id === id ? { ...t, title, category, priority, date, time, description } : t);
            showToast('Task Updated', `"${title}" has been successfully updated.`);
        } else {
            // Create
            if (tasks.length >= 100) {
                showToast('Storage Limit', 'Maximum storage limit (100 tasks) reached.', 'error');
                return;
            }
            const newTask = {
                id: 'task-' + Date.now(),
                title,
                category,
                priority,
                date,
                time,
                description,
                completed: false,
                important: false,
                createdAt: new Date().toISOString()
            };
            tasks.unshift(newTask);
            playSound('add');
            showToast('Task Created', `"${title}" added to your agenda.`);
        }

        closeModal();
        saveAndRender();
    });

    // Filter & Search Event Listeners
    document.querySelectorAll('.nav-item').forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
            item.classList.add('active');
            currentFilter = item.getAttribute('data-filter');
            render();
        });
    });

    document.querySelectorAll('.pill').forEach(pill => {
        pill.addEventListener('click', () => {
            document.querySelectorAll('.pill').forEach(p => p.classList.remove('active'));
            pill.classList.add('active');
            currentPriorityFilter = pill.getAttribute('data-priority');
            render();
        });
    });

    searchInput.addEventListener('input', (e) => {
        searchQuery = e.target.value.toLowerCase().trim();
        render();
    });

    // Sort Dropdown
    sortDropdownBtn.addEventListener('click', () => {
        sortMenu.classList.toggle('show');
    });

    window.addEventListener('click', (e) => {
        if (!sortDropdownBtn.contains(e.target) && !sortMenu.contains(e.target)) {
            sortMenu.classList.remove('show');
        }
    });

    document.querySelectorAll('#sort-menu .dropdown-item').forEach(item => {
        item.addEventListener('click', () => {
            document.querySelectorAll('#sort-menu .dropdown-item').forEach(i => i.classList.remove('active'));
            item.classList.add('active');
            currentSort = item.getAttribute('data-sort');
            currentSortLabel.textContent = `Sort by ${item.textContent}`;
            sortMenu.classList.remove('show');
            render();
        });
    });

    clearCompletedBtn.addEventListener('click', () => {
        const completedCount = tasks.filter(t => t.completed).length;
        if (completedCount === 0) {
            showToast('No Tasks', 'No completed tasks to clear.', 'info');
            return;
        }
        if (confirm(`Are you sure you want to clear ${completedCount} completed task(s)?`)) {
            tasks = tasks.filter(t => !t.completed);
            playSound('delete');
            showToast('Cleaned Up', `Removed ${completedCount} completed task(s).`);
            saveAndRender();
        }
    });

    // Main Render Engine
    function render() {
        const todayStr = new Date().toISOString().split('T')[0];

        // 1. Filter Tasks
        let filteredTasks = tasks.filter(task => {
            // Sidebar filter
            if (currentFilter === 'today' && task.date !== todayStr) return false;
            if (currentFilter === 'upcoming' && task.date <= todayStr) return false;
            if (currentFilter === 'important' && !task.important) return false;
            if (currentFilter === 'completed' && !task.completed) return false;

            // Priority filter
            if (currentPriorityFilter !== 'all' && task.priority !== currentPriorityFilter) return false;

            // Search query
            if (searchQuery) {
                const matchTitle = task.title.toLowerCase().includes(searchQuery);
                const matchDesc = task.description && task.description.toLowerCase().includes(searchQuery);
                const matchCategory = task.category.toLowerCase().includes(searchQuery);
                if (!matchTitle && !matchDesc && !matchCategory) return false;
            }

            return true;
        });

        // 2. Sort Tasks
        filteredTasks.sort((a, b) => {
            if (currentSort === 'date') {
                return new Date(a.date + (a.time ? 'T' + a.time : '')) - new Date(b.date + (b.time ? 'T' + b.time : ''));
            } else if (currentSort === 'priority') {
                const weights = { high: 3, medium: 2, low: 1 };
                return weights[b.priority] - weights[a.priority];
            } else if (currentSort === 'title') {
                return a.title.localeCompare(b.title);
            }
            return 0;
        });

        // 3. Render Task HTML
        taskListEl.innerHTML = '';
        if (filteredTasks.length === 0) {
            emptyStateEl.classList.remove('hidden');
        } else {
            emptyStateEl.classList.add('hidden');
            filteredTasks.forEach(task => {
                const isOverdue = !task.completed && task.date < todayStr;
                const taskEl = document.createElement('div');
                taskEl.className = `task-item ${task.completed ? 'completed' : ''}`;
                taskEl.innerHTML = `
                    <div class="task-left">
                        <label class="custom-checkbox">
                            <input type="checkbox" ${task.completed ? 'checked' : ''} data-id="${task.id}" class="toggle-checkbox">
                            <i class="fa-solid fa-check"></i>
                        </label>
                        <div class="task-content">
                            <div class="task-header-row">
                                <h4 class="task-title" title="${escapeHtml(task.title)}">${escapeHtml(task.title)}</h4>
                            </div>
                            <div class="task-meta">
                                <span class="task-category">${escapeHtml(task.category)}</span>
                                <span class="task-date ${isOverdue ? 'overdue' : ''}">
                                    <i class="fa-regular fa-calendar"></i>
                                    ${formatDate(task.date)} ${task.time ? '• ' + task.time : ''}
                                </span>
                            </div>
                            ${task.description ? `<p class="task-desc">${escapeHtml(task.description)}</p>` : ''}
                        </div>
                    </div>
                    <div class="task-right">
                        <span class="priority-badge ${task.priority}" title="Priority: ${task.priority}"></span>
                        <div class="task-actions">
                            <button class="task-action-btn star ${task.important ? 'active' : ''}" data-id="${task.id}" title="Mark Important">
                                <i class="fa-solid fa-star"></i>
                            </button>
                            <button class="task-action-btn edit" data-id="${task.id}" title="Edit Task">
                                <i class="fa-solid fa-pen-to-square"></i>
                            </button>
                            <button class="task-action-btn delete" data-id="${task.id}" title="Delete Task">
                                <i class="fa-solid fa-trash-can"></i>
                            </button>
                        </div>
                    </div>
                `;
                taskListEl.appendChild(taskEl);
            });
        }

        // 4. Attach Item Listeners
        attachTaskListeners();

        // 5. Update Counters & Stats
        updateStatsAndBadges(todayStr);
    }

    function attachTaskListeners() {
        // Toggle Complete
        document.querySelectorAll('.toggle-checkbox').forEach(box => {
            box.addEventListener('change', (e) => {
                const id = e.target.getAttribute('data-id');
                const task = tasks.find(t => t.id === id);
                if (task) {
                    task.completed = e.target.checked;
                    if (task.completed) {
                        playSound('complete');
                        showToast('Task Completed', `Great job completing "${task.title}"!`);
                    }
                    saveAndRender();
                }
            });
        });

        // Toggle Important
        document.querySelectorAll('.task-action-btn.star').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const id = e.currentTarget.getAttribute('data-id');
                const task = tasks.find(t => t.id === id);
                if (task) {
                    task.important = !task.important;
                    showToast('Updated', task.important ? 'Marked as important' : 'Removed from important', 'info');
                    saveAndRender();
                }
            });
        });

        // Edit Task
        document.querySelectorAll('.task-action-btn.edit').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const id = e.currentTarget.getAttribute('data-id');
                const task = tasks.find(t => t.id === id);
                if (task) openModal(task);
            });
        });

        // Delete Task
        document.querySelectorAll('.task-action-btn.delete').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const id = e.currentTarget.getAttribute('data-id');
                const task = tasks.find(t => t.id === id);
                if (task && confirm(`Delete "${task.title}"?`)) {
                    tasks = tasks.filter(t => t.id !== id);
                    playSound('delete');
                    showToast('Task Deleted', 'Task removed from your agenda.', 'info');
                    saveAndRender();
                }
            });
        });
    }

    function updateStatsAndBadges(todayStr) {
        const total = tasks.length;
        const completed = tasks.filter(t => t.completed).length;
        const pending = total - completed;
        const rate = total > 0 ? Math.round((completed / total) * 100) : 0;

        // Stat widgets
        statTotal.textContent = total;
        statRate.textContent = `${rate}%`;
        pendingCountText.textContent = `${pending} task${pending === 1 ? '' : 's'}`;

        // Greeting dynamic name
        dynamicGreeting.textContent = `Good day, Sarah ✨`;

        // Storage progress
        storageCount.textContent = `${total}/100`;
        storageProgress.style.width = `${(total / 100) * 100}%`;

        // Badges
        badgeAll.textContent = total;
        badgeToday.textContent = tasks.filter(t => t.date === todayStr).length;
        badgeUpcoming.textContent = tasks.filter(t => t.date > todayStr).length;
        badgeImportant.textContent = tasks.filter(t => t.important).length;
        badgeCompleted.textContent = completed;
    }

    function formatDate(dateStr) {
        const [year, month, day] = dateStr.split('-');
        const dateObj = new Date(year, month - 1, day);
        const todayStr = new Date().toISOString().split('T')[0];
        const tomorrowStr = new Date(Date.now() + 86400000).toISOString().split('T')[0];

        if (dateStr === todayStr) return 'Today';
        if (dateStr === tomorrowStr) return 'Tomorrow';

        return dateObj.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
    }

    function escapeHtml(str) {
        return str.replace(/[&<>'"]/g, 
            tag => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[tag] || tag)
        );
    }

    // Initial Render Call
    render();
});