p = 'views/templates/pages/coder.html'
s = open(p, encoding='utf-8').read()
print('coder-btn count:', s.count('.coder-btn {'))
print('coder-tabs count:', s.count('.coder-tabs {'))
print('coder-tab count:', s.count('.coder-tab {'))
print('total lines:', s.count(chr(10)))
