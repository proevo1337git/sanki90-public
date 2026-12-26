#!/usr/bin/env python3
"""Dopisuje do nginx przekierowanie /sanki90/api/ na serwer rekordów. Uruchom jako root: python3 nginx_wpis.py DOMENA [port]

Robi kopię pliku, sprawdza konfigurację (nginx -t) i przy błędzie przywraca poprzednią wersję."""
import os, re, shutil, subprocess, sys, time

DOMENA, SCIEZKA = '', '/sanki90/api/'   # domenę podaje się przy uruchomieniu


def bloki(t):
    """Bloki server { } jako (początek treści, koniec treści); komentarze i napisy nie liczą się do nawiasów."""
    czysty = re.sub(r'#[^\n]*|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', lambda m: ' ' * len(m[0]), t)
    for m in re.finditer(r'(?<![\w-])server\s*\{', czysty):
        gl, i = 1, m.end()
        while i < len(czysty) and gl:
            gl += {'{': 1, '}': -1}.get(czysty[i], 0)
            i += 1
        yield m.end(), i - 1, czysty[m.end():i - 1]


def pasuje(b):
    return bool(re.search(r'\blisten\s[^;]*\b443\b', b)) and any(DOMENA in n.split() for n in re.findall(r'\bserver_name\s+([^;]+);', b))


def wstaw(t, port):
    """Zwraca (nowa treść albo None, ile bloków pasuje, czy wpis już jest)."""
    p = [(a, t[a:z]) for a, z, b in bloki(t) if pasuje(b)]
    if len(p) != 1:
        return None, len(p), False
    a, tresc = p[0]
    if re.search(r'^\s*location[^\n{]*' + re.escape(SCIEZKA), tresc, re.M):
        return None, 1, True
    wpis = f'''
    # rekordy gry Sanki '90
    location ^~ {SCIEZKA} {{
        proxy_pass http://127.0.0.1:{port};
        proxy_set_header X-Real-IP $remote_addr;
        client_max_body_size 2k;
    }}
'''
    return t[:a] + wpis + t[a:], 1, False


def main():
    global DOMENA
    if len(sys.argv) < 2:
        sys.exit('Użycie: python3 nginx_wpis.py DOMENA [port]')
    DOMENA = sys.argv[1]
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8790
    try:
        r = subprocess.run(['nginx', '-T'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except FileNotFoundError:
        sys.exit('Nie ma polecenia nginx. Być może działa w kontenerze. Nic nie zmieniłem.')
    if r.returncode:
        sys.exit('Obecna konfiguracja nginx ma błąd, nic nie zmieniłem:\n' + r.stderr.decode(errors='replace'))
    pliki = {os.path.realpath(p) for p in re.findall(r'^# configuration file (.+):$', r.stdout.decode(errors='replace'), re.M)}
    ile, cel = 0, None
    for p in sorted(pliki):
        with open(p, encoding='utf-8', errors='surrogateescape', newline='') as f:
            nowy, n, jest = wstaw(f.read(), port)
        if jest:
            print('Wpis już jest w', p); return
        ile += n
        cel = (p, nowy) if nowy else cel
    if ile != 1 or not cel:
        sys.exit(f'Pasujących bloków server dla {DOMENA} na porcie 443: {ile}, a powinien być jeden. Nic nie zmieniłem.')
    p, nowy = cel
    kopia = f'/root/{os.path.basename(p)}.kopia-{time.strftime("%Y%m%d-%H%M%S")}'
    shutil.copy2(p, kopia)
    with open(p, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
        f.write(nowy)
    t = subprocess.run(['nginx', '-t'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if t.returncode:
        shutil.copy2(kopia, p)
        sys.exit('nginx odrzucił wpis, przywróciłem poprzednią wersję:\n' + t.stdout.decode(errors='replace'))
    subprocess.run(['systemctl', 'reload', 'nginx'], check=True)
    print(f'Dopisano w {p}, nginx przeładowany. Kopia: {kopia}')


if __name__ == '__main__':
    main()
