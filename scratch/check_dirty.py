p = "views/templates/pages/coder.html"
s = open(p, encoding="utf-8").read()
keywords = ["dirty", "scheduleCoderAutoSave", "openCoderTabs.set", "closeCoderTab(relPath"]
for kw in keywords:
    print("=== " + kw + " ===")
    for i, l in enumerate(s.splitlines()):
        if kw in l:
            print("  L" + str(i+1) + ": " + l.strip()[:100])
