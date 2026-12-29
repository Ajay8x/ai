p = "views/templates/pages/coder.html"
s = open(p, encoding="utf-8").read()
print("before:", s.count(".coder-btn {"))
# The duplicate block appears 3 times; keep first, remove rest
import re
# Find all occurrences of the canonical block start marker
marker = ".coder-btn {\n    background: rgba(255, 255, 255, 0.06);"
positions = [m.start() for m in re.finditer(re.escape(marker), s)]
print("positions:", positions)
if len(positions) >= 2:
    # Keep first, remove from second occurrence to end of last occurrence
    # Find end of last duplicate block (next .coder-editor-wrap after last marker)
    last_marker = positions[-1]
    end_marker = ".coder-editor-wrap {"
    end_pos = s.find(end_marker, last_marker)
    # Remove everything between first block end and the editor-wrap
    first_end = s.find(end_marker, positions[0])
    # Keep up to first_end, then jump to end_pos
    s = s[:first_end] + s[end_pos:]
    open(p, "w", encoding="utf-8").write(s)
    print("after:", s.count(".coder-btn {"))
else:
    print("no duplicates to remove")
