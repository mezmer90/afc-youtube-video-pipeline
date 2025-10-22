/**
 * Unsaved Changes Tracker
 * Global state management for tracking unsaved changes across the application
 */

class UnsavedChangesTracker {
  constructor() {
    this.hasChanges = false;
    this.trackedInputs = new Set();
    this.originalValues = new Map();
  }

  /**
   * Track an input element for changes
   * @param {HTMLElement} element - Input, textarea, or select element
   * @param {string} identifier - Unique identifier for this input
   */
  track(element, identifier) {
    if (!element) return;

    // Store original value
    const value = this.getElementValue(element);
    this.originalValues.set(identifier, value);
    this.trackedInputs.add(identifier);

    // Add change listeners
    const events = ['input', 'change'];
    events.forEach(eventType => {
      element.addEventListener(eventType, () => {
        this.checkChanges(identifier, element);
      });
    });
  }

  /**
   * Get the current value of an element
   */
  getElementValue(element) {
    if (element.type === 'checkbox') {
      return element.checked;
    }
    return element.value;
  }

  /**
   * Check if an element has changed from its original value
   */
  checkChanges(identifier, element) {
    const originalValue = this.originalValues.get(identifier);
    const currentValue = this.getElementValue(element);

    // Update global flag
    this.updateGlobalFlag();
  }

  /**
   * Update global hasChanges flag by checking all tracked inputs
   */
  updateGlobalFlag() {
    this.hasChanges = false;

    for (const identifier of this.trackedInputs) {
      const element = document.querySelector(`[data-unsaved-id="${identifier}"]`);
      if (element) {
        const originalValue = this.originalValues.get(identifier);
        const currentValue = this.getElementValue(element);

        if (originalValue !== currentValue) {
          this.hasChanges = true;
          break;
        }
      }
    }
  }

  /**
   * Mark all tracked inputs as saved (update original values)
   */
  markAsSaved() {
    for (const identifier of this.trackedInputs) {
      const element = document.querySelector(`[data-unsaved-id="${identifier}"]`);
      if (element) {
        const currentValue = this.getElementValue(element);
        this.originalValues.set(identifier, currentValue);
      }
    }
    this.hasChanges = false;
  }

  /**
   * Reset tracker (clear all tracked inputs)
   */
  reset() {
    this.hasChanges = false;
    this.trackedInputs.clear();
    this.originalValues.clear();
  }

  /**
   * Check if there are unsaved changes
   * @returns {boolean}
   */
  hasUnsavedChanges() {
    this.updateGlobalFlag();
    return this.hasChanges;
  }
}

// Create global instance
window.unsavedChanges = new UnsavedChangesTracker();
