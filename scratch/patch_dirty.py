import re

p = "views/templates/pages/coder.html"
s = open(p, encoding="utf-8").read()

# 1. renderCoderTabs - add dirty dot
old = "bar.innerHTML = Array.from(openCoderTabs.keys()).map(p => {\n        const name = p.split('/').pop();\n        const safe = p.replace(/\\\\/g, '/').replace(/'/g, \"\\\\'\");\n        return `<span class=\"coder-tab ${p === activeCoderTabPath ? 'active' : ''}\" onclick=\"switchCoderTab('${safe}')\" title=\"${p}\">\n            <span>${name}</span>\n            <span onclick=\"closeCoderTab('${safe}', event)\" style=\"opacity:0.7; margin-left:2px;\">×</span>\n        </span>`;\n    }).join('');"
new = "bar.innerHTML = Array.from(openCoderTabs.keys()).map(p => {\n        const name = p.split('/').pop();\n        const safe = p.replace(/\\\\/g, '/').replace(/'/g, \"\\\\'\");\n        const tab = openCoderTabs.get(p);\n        const dirty = (tab && tab.dirty) ? '<span style=\"color:var(--accent-amber);margin-right:2px;\">●</span>' : '';\n        return `<span class=\"coder-tab ${p === activeCoderTabPath ? 'active' : ''}\" onclick=\"switchCoderTab('${safe}')\" title=\"${p}\">\n            ${dirty}<span>${name}</span>\n            <span onclick=\"closeCoderTab('${safe}', event)\" style=\"opacity:0.7; margin-left:2px;\">×</span>\n        </span>`;\n    }).join('');"
assert old in s, "renderCoderTabs not found"
s = s.replace(old, new)

# 2. scheduleCoderAutoSave - mark dirty
old = "function scheduleCoderAutoSave() {\n    if (!coderAutoSaveEnabled) return;"
new = "function scheduleCoderAutoSave() {\n    const relPath = document.getElementById('coderActiveFile').textContent;\n    if (relPath && relPath !== 'scratch.py' && openCoderTabs.has(relPath)) {\n        openCoderTabs.get(relPath).dirty = true;\n        renderCoderTabs();\n    }\n    if (!coderAutoSaveEnabled) return;"
assert old in s, "scheduleCoderAutoSave not found"
s = s.replace(old, new)

# Remove duplicate relPath declaration
s = s.replace(
    "    const relPath = document.getElementById('coderActiveFile').textContent;\n    const relPath = document.getElementById('coderActiveFile').textContent;\n",
    "    const relPath = document.getElementById('coderActiveFile').textContent;\n"
)

# 3. openCoderFile - add dirty flag
s = s.replace(
    "openCoderTabs.set(relPath, { content, lang });",
    "openCoderTabs.set(relPath, { content, lang, dirty: false });"
)

# 4. saveActiveCoderFile - clear dirty (both paths)
s = s.replace(
    "if (window.showToast && !silent) window.showToast(`Saved ${relPath} to PC`, 'success');\n                return;",
    "if (window.showToast && !silent) window.showToast(`Saved ${relPath} to PC`, 'success');\n                if (openCoderTabs.has(relPath)) { openCoderTabs.get(relPath).dirty = false; renderCoderTabs(); }\n                return;"
)
s = s.replace(
    "if (window.showToast && !silent) window.showToast(`Saved ${relPath} (${data.bytes} bytes)`, 'success');",
    "if (window.showToast && !silent) window.showToast(`Saved ${relPath} (${data.bytes} bytes)`, 'success');\n        if (openCoderTabs.has(relPath)) { openCoderTabs.get(relPath).dirty = false; renderCoderTabs(); }"
)

# 5. closeCoderTab - warn if dirty
old = "function closeCoderTab(relPath, event) {\n    if (event) event.stopPropagation();\n    openCoderTabs.delete(relPath);"
new = "function closeCoderTab(relPath, event) {\n    if (event) event.stopPropagation();\n    const _tab = openCoderTabs.get(relPath);\n    if (_tab && _tab.dirty && !confirm('\"' + relPath + '\" has unsaved changes. Close anyway?')) return;\n    openCoderTabs.delete(relPath);"
assert old in s, "closeCoderTab not found"
s = s.replace(old, new)

open(p, "w", encoding="utf-8").write(s)
print("patch applied OK")
"