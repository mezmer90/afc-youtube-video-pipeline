/**
 * Mobile Detection and Desktop-Only Warning
 *
 * This script detects mobile and tablet devices and shows a message
 * instructing users to open the app on a desktop or laptop.
 */

(function() {
    'use strict';

    /**
     * Detect if the current device is mobile or tablet
     */
    function isMobileOrTablet() {
        // Check user agent for mobile indicators
        const userAgent = navigator.userAgent || navigator.vendor || window.opera;

        // Mobile device detection
        const mobileRegex = /android|webos|iphone|ipad|ipod|blackberry|iemobile|opera mini|mobile|tablet/i;
        if (mobileRegex.test(userAgent.toLowerCase())) {
            return true;
        }

        // Check screen width (mobile/tablet typically < 1024px)
        if (window.innerWidth < 1024) {
            return true;
        }

        // Check for touch-only devices (no mouse)
        if ('ontouchstart' in window && !window.matchMedia('(pointer: fine)').matches) {
            return true;
        }

        return false;
    }

    /**
     * Show desktop-only message overlay
     */
    function showDesktopOnlyMessage() {
        // Create overlay
        const overlay = document.createElement('div');
        overlay.id = 'desktop-only-overlay';
        overlay.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: linear-gradient(135deg, #0a0a0f 0%, #1a1a2e 100%);
            z-index: 10000;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 2rem;
        `;

        // Create message container
        const messageContainer = document.createElement('div');
        messageContainer.style.cssText = `
            max-width: 500px;
            text-align: center;
            color: #e0e0e0;
        `;

        // Create icon
        const icon = document.createElement('div');
        icon.style.cssText = `
            font-size: 4rem;
            margin-bottom: 1.5rem;
        `;
        icon.textContent = '💻';

        // Create title
        const title = document.createElement('h1');
        title.style.cssText = `
            font-size: 1.75rem;
            font-weight: 700;
            background: linear-gradient(135deg, #00d4ff, #a855f7);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            margin-bottom: 1rem;
        `;
        title.textContent = 'Desktop Only Application';

        // Create message
        const message = document.createElement('p');
        message.style.cssText = `
            font-size: 1.1rem;
            line-height: 1.6;
            color: #b0b0b0;
            margin-bottom: 2rem;
        `;
        message.textContent = 'This application is designed for desktop and laptop computers only. Please open this page on a desktop or laptop for the best experience.';

        // Create features list
        const featuresList = document.createElement('div');
        featuresList.style.cssText = `
            text-align: left;
            display: inline-block;
            margin-bottom: 2rem;
        `;

        const features = [
            '✓ Large screen required for video editing',
            '✓ Complex UI not optimized for mobile',
            '✓ File management requires desktop browser'
        ];

        features.forEach(feature => {
            const featureItem = document.createElement('div');
            featureItem.style.cssText = `
                padding: 0.5rem 0;
                color: #00d4ff;
                font-size: 0.95rem;
            `;
            featureItem.textContent = feature;
            featuresList.appendChild(featureItem);
        });

        // Create device info (for debugging)
        const deviceInfo = document.createElement('div');
        deviceInfo.style.cssText = `
            margin-top: 2rem;
            padding-top: 2rem;
            border-top: 1px solid rgba(255, 255, 255, 0.1);
            font-size: 0.75rem;
            color: #666;
        `;
        deviceInfo.innerHTML = `
            <div style="margin-bottom: 0.5rem;">Screen: ${window.innerWidth}x${window.innerHeight}</div>
            <div>User Agent: ${navigator.userAgent.substring(0, 60)}...</div>
        `;

        // Assemble message
        messageContainer.appendChild(icon);
        messageContainer.appendChild(title);
        messageContainer.appendChild(message);
        messageContainer.appendChild(featuresList);
        messageContainer.appendChild(deviceInfo);

        overlay.appendChild(messageContainer);
        document.body.appendChild(overlay);

        // Prevent scrolling on body
        document.body.style.overflow = 'hidden';
    }

    /**
     * Initialize mobile detection
     */
    function init() {
        // Wait for DOM to be ready
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', function() {
                if (isMobileOrTablet()) {
                    showDesktopOnlyMessage();
                }
            });
        } else {
            // DOM is already ready
            if (isMobileOrTablet()) {
                showDesktopOnlyMessage();
            }
        }

        // Also check on window resize (if user rotates device or resizes browser)
        let resizeTimeout;
        window.addEventListener('resize', function() {
            clearTimeout(resizeTimeout);
            resizeTimeout = setTimeout(function() {
                const overlay = document.getElementById('desktop-only-overlay');
                const shouldShow = isMobileOrTablet();

                if (shouldShow && !overlay) {
                    showDesktopOnlyMessage();
                } else if (!shouldShow && overlay) {
                    overlay.remove();
                    document.body.style.overflow = '';
                }
            }, 250);
        });
    }

    // Run initialization
    init();
})();
