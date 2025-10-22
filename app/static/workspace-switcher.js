/**
 * Workspace Switcher Component
 * Manages workspace switching and displays current workspace
 */

class WorkspaceSwitcher {
  constructor(containerElement) {
    this.container = containerElement;
    this.currentWorkspace = null;
    this.workspaces = [];
    this.init();
  }

  async init() {
    await this.loadWorkspaces();
    this.render();
    this.attachEventListeners();
  }

  async loadWorkspaces() {
    try {
      const response = await fetch('/api/workspaces');
      const data = await response.json();

      if (data.success) {
        this.workspaces = data.workspaces;
        this.currentWorkspace = data.workspaces.find(
          w => w.id === data.active_workspace
        );
      }
    } catch (error) {
      console.error('Failed to load workspaces:', error);
    }
  }

  render() {
    if (!this.currentWorkspace) {
      this.container.innerHTML = '';
      return;
    }

    this.container.innerHTML = `
      <div class="workspace-switcher">
        <button class="workspace-trigger" id="workspaceTrigger">
          <span class="workspace-icon">${this.currentWorkspace.icon}</span>
          <span class="workspace-name">${this.currentWorkspace.name}</span>
          <span class="workspace-arrow">▼</span>
        </button>
        <div class="workspace-dropdown" id="workspaceDropdown">
          <div class="workspace-dropdown-header">
            <span>Switch Workspace</span>
            <a href="/workspaces" class="workspace-manage-link">Manage</a>
          </div>
          <div class="workspace-list">
            ${this.workspaces.map(workspace => `
              <div class="workspace-item ${workspace.id === this.currentWorkspace.id ? 'active' : ''}"
                   data-workspace-id="${workspace.id}">
                <span class="workspace-item-icon" style="color: ${workspace.color}">
                  ${workspace.icon}
                </span>
                <div class="workspace-item-info">
                  <div class="workspace-item-name">${workspace.name}</div>
                  <div class="workspace-item-stats">
                    ${workspace.statistics.projects} projects •
                    ${workspace.statistics.topics.total} topics •
                    ${workspace.statistics.clusters} clusters
                  </div>
                </div>
                ${workspace.id === this.currentWorkspace.id ? '<span class="workspace-checkmark">✓</span>' : ''}
              </div>
            `).join('')}
          </div>
          <div class="workspace-dropdown-footer">
            <a href="/workspaces" class="btn btn-primary btn-sm" style="width: 100%;">
              + Create New Workspace
            </a>
          </div>
        </div>
      </div>
    `;
  }

  attachEventListeners() {
    const trigger = document.getElementById('workspaceTrigger');
    const dropdown = document.getElementById('workspaceDropdown');

    if (!trigger || !dropdown) return;

    // Toggle dropdown
    trigger.addEventListener('click', (e) => {
      e.stopPropagation();
      dropdown.classList.toggle('active');
    });

    // Close dropdown when clicking outside
    document.addEventListener('click', () => {
      dropdown.classList.remove('active');
    });

    // Prevent dropdown from closing when clicking inside
    dropdown.addEventListener('click', (e) => {
      e.stopPropagation();
    });

    // Handle workspace switching
    const workspaceItems = dropdown.querySelectorAll('.workspace-item:not(.active)');
    workspaceItems.forEach(item => {
      item.addEventListener('click', async () => {
        const workspaceId = item.dataset.workspaceId;
        await this.switchWorkspace(workspaceId);
      });
    });
  }

  async switchWorkspace(workspaceId) {
    try {
      // Check for unsaved changes
      if (window.unsavedChanges && window.unsavedChanges.hasUnsavedChanges()) {
        const confirmed = await this.showUnsavedChangesModal();
        if (!confirmed) {
          return; // User cancelled
        }
      }

      const response = await fetch(`/api/workspaces/${workspaceId}/activate`, {
        method: 'POST'
      });

      const data = await response.json();

      if (data.success) {
        // Redirect to clusters page for the new workspace
        window.location.href = '/clusters';
      } else {
        alert('Failed to switch workspace: ' + data.error);
      }
    } catch (error) {
      console.error('Failed to switch workspace:', error);
      alert('Failed to switch workspace');
    }
  }

  /**
   * Show confirmation modal for unsaved changes
   * @returns {Promise<boolean>} True if user confirms, false if cancelled
   */
  showUnsavedChangesModal() {
    return new Promise((resolve) => {
      // Create modal
      const modal = document.createElement('div');
      modal.className = 'workspace-switch-modal';
      modal.innerHTML = `
        <div class="workspace-switch-modal-overlay"></div>
        <div class="workspace-switch-modal-content">
          <div class="workspace-switch-modal-header">
            <h3>⚠️ Unsaved Changes</h3>
          </div>
          <div class="workspace-switch-modal-body">
            <p>You have unsaved changes in the current workspace.</p>
            <p>If you switch workspaces now, your changes will be lost.</p>
          </div>
          <div class="workspace-switch-modal-footer">
            <button class="btn btn-secondary" id="cancelSwitch">Cancel</button>
            <button class="btn btn-danger" id="confirmSwitch">Switch Anyway</button>
          </div>
        </div>
      `;

      document.body.appendChild(modal);

      // Add event listeners
      document.getElementById('cancelSwitch').addEventListener('click', () => {
        document.body.removeChild(modal);
        resolve(false);
      });

      document.getElementById('confirmSwitch').addEventListener('click', () => {
        document.body.removeChild(modal);
        resolve(true);
      });

      // Close on overlay click
      modal.querySelector('.workspace-switch-modal-overlay').addEventListener('click', () => {
        document.body.removeChild(modal);
        resolve(false);
      });
    });
  }
}

// Initialize workspace switcher when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
  // Try sidebar container first, then fallback to header/other containers
  const sidebarContainer = document.getElementById('workspace-switcher-sidebar');
  const headerContainer = document.getElementById('workspace-switcher-container');
  const container = sidebarContainer || headerContainer || document.getElementById('workspaceSwitcherContainer');

  if (container) {
    new WorkspaceSwitcher(container);
  }
});
