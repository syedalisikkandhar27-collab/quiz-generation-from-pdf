// Theme management for EduQuiz Pro
class ThemeManager {
    constructor() {
        this.currentTheme = this.getStoredTheme() || this.getPreferredTheme();
        this.themeToggle = document.getElementById('theme-toggle');
        this.themeIcon = document.getElementById('theme-icon');
        
        this.initializeTheme();
        this.initializeEventListeners();
    }
    
    getStoredTheme() {
        return localStorage.getItem('theme');
    }
    
    setStoredTheme(theme) {
        localStorage.setItem('theme', theme);
    }
    
    getPreferredTheme() {
        if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
            return 'dark';
        }
        return 'light';
    }
    
    setTheme(theme) {
        if (theme === 'auto') {
            document.documentElement.setAttribute('data-bs-theme', this.getPreferredTheme());
        } else {
            document.documentElement.setAttribute('data-bs-theme', theme);
        }
        
        this.updateThemeIcon(theme);
        this.currentTheme = theme;
        this.setStoredTheme(theme);
    }
    
    updateThemeIcon(theme) {
        if (!this.themeIcon) return;
        
        // Remove existing icon classes
        this.themeIcon.removeAttribute('data-feather');
        
        // Set new icon based on theme
        if (theme === 'dark') {
            this.themeIcon.setAttribute('data-feather', 'sun');
            this.themeToggle.setAttribute('title', 'Switch to light mode');
        } else {
            this.themeIcon.setAttribute('data-feather', 'moon');
            this.themeToggle.setAttribute('title', 'Switch to dark mode');
        }
        
        // Re-initialize feather icons if available
        if (typeof feather !== 'undefined') {
            feather.replace();
        }
    }
    
    toggleTheme() {
        const newTheme = this.currentTheme === 'dark' ? 'light' : 'dark';
        this.setTheme(newTheme);
        
        // Add smooth transition effect
        document.body.style.transition = 'background-color 0.3s ease, color 0.3s ease';
        setTimeout(() => {
            document.body.style.transition = '';
        }, 300);
        
        // Dispatch custom event for other components to listen to
        window.dispatchEvent(new CustomEvent('themeChanged', {
            detail: { theme: newTheme }
        }));
    }
    
    initializeTheme() {
        this.setTheme(this.currentTheme);
        
        // Listen for system theme changes
        if (window.matchMedia) {
            window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (e) => {
                if (this.currentTheme === 'auto') {
                    this.setTheme('auto');
                }
            });
        }
    }
    
    initializeEventListeners() {
        if (this.themeToggle) {
            this.themeToggle.addEventListener('click', (e) => {
                e.preventDefault();
                this.toggleTheme();
            });
        }
        
        // Keyboard shortcut (Ctrl+Shift+T) to toggle theme
        document.addEventListener('keydown', (e) => {
            if (e.ctrlKey && e.shiftKey && e.key === 'T') {
                e.preventDefault();
                this.toggleTheme();
            }
        });
    }
    
    // Method to get current effective theme (resolves 'auto' to actual theme)
    getEffectiveTheme() {
        if (this.currentTheme === 'auto') {
            return this.getPreferredTheme();
        }
        return this.currentTheme;
    }
    
    // Method for other components to check if dark mode is active
    isDarkMode() {
        return this.getEffectiveTheme() === 'dark';
    }
}

// Initialize theme manager when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.themeManager = new ThemeManager();
});

// Additional utility functions for theme-aware components
window.addThemeListener = function(callback) {
    window.addEventListener('themeChanged', callback);
};

window.removeThemeListener = function(callback) {
    window.removeEventListener('themeChanged', callback);
};

// Auto-adjust chart colors, image filters, etc. based on theme
window.addEventListener('themeChanged', (e) => {
    const isDark = e.detail.theme === 'dark';
    
    // Adjust images that might need different styles in dark mode
    document.querySelectorAll('img.theme-adaptive').forEach(img => {
        if (isDark) {
            img.style.filter = 'invert(1) hue-rotate(180deg)';
        } else {
            img.style.filter = '';
        }
    });
    
    // Adjust code blocks or syntax highlighting if present
    document.querySelectorAll('pre, code').forEach(codeBlock => {
        if (isDark) {
            codeBlock.classList.add('dark-theme');
        } else {
            codeBlock.classList.remove('dark-theme');
        }
    });
    
    // Trigger re-render for charts if Chart.js is present
    if (typeof Chart !== 'undefined') {
        Chart.helpers.each(Chart.instances, (instance) => {
            if (instance.chart) {
                instance.chart.update();
            }
        });
    }
});
// ✅ Custom manual theme switch from dropdown
window.setTheme = function (theme) {
    document.documentElement.setAttribute('data-bs-theme', theme);
    localStorage.setItem('theme', theme);

    // Update icon
    const icon = document.getElementById('theme-icon');
    if (icon) {
        icon.setAttribute('data-feather', theme === 'dark' ? 'moon' : 'sun');
        feather.replace();
    }

    // Fire event for other components (if needed)
    window.dispatchEvent(new CustomEvent('themeChanged', {
        detail: { theme: theme }
    }));
};

// Export for module use if needed
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { ThemeManager };
}

