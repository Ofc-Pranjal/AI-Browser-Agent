# JS script to extract interactive elements with coordinates and overlay numbers
JS_GET_INTERACTIVE_ELEMENTS = """
() => {
    // Remove existing highlights/overlays first if any
    const existingOverlays = document.querySelectorAll('.ai-browser-agent-overlay');
    existingOverlays.forEach(el => el.remove());

    const interactiveSelectors = [
        'a', 'button', 'input', 'select', 'textarea',
        '[role="button"]', '[role="link"]', '[role="checkbox"]',
        '[role="radio"]', '[tabindex]:not([tabindex="-1"])'
    ];

    const elements = Array.from(document.querySelectorAll(interactiveSelectors.join(',')));
    const results = [];
    let idCounter = 1;

    elements.forEach(el => {
        const rect = el.getBoundingClientRect();
        
        // Skip hidden or tiny elements
        if (rect.width === 0 || rect.height === 0) return;
        
        // Check computed style to ensure visible
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || parseFloat(style.opacity) === 0) {
            return;
        }

        // Get inner text or input values/labels
        let text = el.innerText || el.placeholder || el.getAttribute('aria-label') || el.value || '';
        text = text.trim().substring(0, 100); // Truncate long text

        const tagName = el.tagName.toLowerCase();
        const role = el.getAttribute('role') || '';
        const type = el.getAttribute('type') || '';

        // Generate selector (simplified ID or class name, or full path if needed)
        let selector = tagName;
        if (el.id) {
            selector += `#${el.id}`;
        } else if (el.className) {
            const classes = Array.from(el.classList).filter(c => !c.includes('ai-browser-agent')).join('.');
            if (classes) selector += `.${classes}`;
        }

        results.push({
            id: idCounter,
            tagName,
            type,
            role,
            text,
            box: {
                x: rect.left + window.scrollX,
                y: rect.top + window.scrollY,
                width: rect.width,
                height: rect.height,
                cx: rect.left + rect.width / 2,
                cy: rect.top + rect.height / 2
            }
        });

        // Add a visual overlay tag on the webpage
        const overlay = document.createElement('div');
        overlay.className = 'ai-browser-agent-overlay';
        overlay.style.position = 'absolute';
        overlay.style.left = `${rect.left + window.scrollX}px`;
        overlay.style.top = `${rect.top + window.scrollY}px`;
        overlay.style.width = `${rect.width}px`;
        overlay.style.height = `${rect.height}px`;
        overlay.style.border = '1.5px solid red';
        overlay.style.pointerEvents = 'none';
        overlay.style.zIndex = '9999999';
        overlay.style.boxSizing = 'border-box';

        const badge = document.createElement('span');
        badge.innerText = idCounter;
        badge.style.position = 'absolute';
        badge.style.top = '0px';
        badge.style.left = '0px';
        badge.style.background = 'red';
        badge.style.color = 'white';
        badge.style.fontSize = '10px';
        badge.style.fontWeight = 'bold';
        badge.style.padding = '1px 3px';
        badge.style.borderRadius = '3px';
        badge.style.lineHeight = '1';
        
        overlay.appendChild(badge);
        document.body.appendChild(overlay);

        idCounter++;
    });

    return results;
}
"""

# JS script to clean up overlays
JS_CLEANUP_OVERLAYS = """
() => {
    const existingOverlays = document.querySelectorAll('.ai-browser-agent-overlay');
    existingOverlays.forEach(el => el.remove());
}
"""
