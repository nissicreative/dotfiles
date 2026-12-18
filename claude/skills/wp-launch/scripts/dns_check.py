#!/usr/bin/env python3
"""DNS and email-auth snapshot for a domain, before and after cutover.

Usage:
  dns_check.py <domain> [--expect-ip 1.2.3.4] [--json out.json]

Reports: nameservers (Cloudflare or not), apex/www A/AAAA/CNAME, whether the records are
proxied through Cloudflare, MX, SPF (count, lookups, ~all/-all), DMARC, DKIM for common
selectors (including the subdomain records Resend and Forge use), and CAA. With --expect-ip,
checks that apex and www resolve to it (only meaningful when they are not proxied).

Run it before cutover to record the current IPs (the rollback target) and after to confirm.
Needs `dig` (macOS has it).
"""
import argparse, ipaddress, json, re, subprocess

CF_RANGES = ['173.245.48.0/20', '103.21.244.0/22', '103.22.200.0/22', '103.31.4.0/22', '141.101.64.0/18',
             '108.162.192.0/18', '190.93.240.0/20', '188.114.96.0/20', '197.234.240.0/22', '198.41.128.0/17',
             '162.158.0.0/15', '104.16.0.0/13', '104.24.0.0/14', '172.64.0.0/13', '131.0.72.0/22']
DKIM_SELECTORS = ['google', 'resend', 'default', 'selector1', 'selector2', 'k1', 'k2', 's1', 's2', 'pm',
                  'mandrill', 'mailjet', 'smtp', 'dkim', 'mail', 'x', 'forge', 'zoho', 'protonmail']
SEND_SUBDOMAINS = ['send', 'mail', 'email', 'bounces', 'em']


def dig(name, rtype):
    try:
        out = subprocess.run(['dig', '+short', rtype, name], capture_output=True, text=True, timeout=10).stdout
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return []
    return [line.strip().strip('"') if rtype != 'TXT' else line.strip() for line in out.splitlines() if line.strip()]


def txt(name):
    return [re.sub(r'"\s*"', '', r).strip('"') for r in dig(name, 'TXT')]


def is_cf(ip):
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(a in ipaddress.ip_network(r) for r in CF_RANGES)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('domain')
    ap.add_argument('--expect-ip')
    ap.add_argument('--json')
    a = ap.parse_args()
    d = a.domain.lower().removeprefix('www.')
    rep, notes = {}, []

    ns = dig(d, 'NS')
    rep['ns'] = ns
    cf_dns = any('cloudflare' in n for n in ns)
    print(f'NS      {", ".join(ns) or "(none)"}{"  [Cloudflare DNS]" if cf_dns else ""}')

    for host in (d, f'www.{d}'):
        cname = dig(host, 'CNAME')
        a4 = [x for x in dig(host, 'A') if re.match(r'^\d+\.\d+\.\d+\.\d+$', x)]
        a6 = dig(host, 'AAAA')
        proxied = bool(a4) and all(is_cf(x) for x in a4)
        rep[host] = {'cname': cname, 'a': a4, 'aaaa': a6, 'cloudflare_proxied': proxied}
        tag = '  [proxied by Cloudflare: origin IP hidden, check the dashboard]' if proxied else ''
        print(f'A       {host}: {", ".join(a4) or "-"}{"  CNAME " + cname[0] if cname else ""}{tag}')
        if a.expect_ip and not proxied and a.expect_ip not in a4:
            notes.append(f'FAIL {host} resolves to {a4}, expected {a.expect_ip}')
        if not a4 and not cname:
            notes.append(f'FAIL {host} does not resolve')

    mx = dig(d, 'MX')
    rep['mx'] = mx
    print(f'MX      {", ".join(mx) or "(none)"}')

    apex_txt = txt(d)
    spf = [t for t in apex_txt if t.lower().startswith('v=spf1')]
    rep['spf'] = spf
    if len(spf) > 1:
        notes.append(f'FAIL {len(spf)} SPF records on {d}; receivers treat that as a permerror. Merge them into one.')
    elif not spf:
        notes.append(f'WARN no SPF on {d}. Only matters if mail is sent as @{d} from the mailbox host; '
                     'add v=spf1 with that host\'s include and ~all.')
    else:
        s = spf[0]
        lookups = len(re.findall(r'\b(include:|a\b|a:|mx\b|mx:|ptr|exists:|redirect=)', s))
        print(f'SPF     {s}  ({lookups} DNS lookups)')
        if lookups > 10:
            notes.append('FAIL SPF needs more than 10 DNS lookups (permerror)')
        if s.rstrip().endswith('+all'):
            notes.append('FAIL SPF ends in +all (anyone can send as this domain)')

    dmarc = [t for t in txt(f'_dmarc.{d}') if t.lower().startswith('v=dmarc1')]
    rep['dmarc'] = dmarc
    if not dmarc:
        notes.append(f'WARN no DMARC. Add TXT _dmarc.{d} "v=DMARC1; p=none; rua=mailto:..." '
                     '(Cloudflare: Email > DMARC Management creates one with a report address).')
    else:
        print(f'DMARC   {dmarc[0]}')
        if len(dmarc) > 1:
            notes.append('FAIL more than one DMARC record')
        if 'rua=' not in dmarc[0]:
            notes.append('WARN DMARC has no rua= report address, so failures go unseen')

    found = {}
    for sel in DKIM_SELECTORS:
        recs = [t for t in txt(f'{sel}._domainkey.{d}') if 'p=' in t] or dig(f'{sel}._domainkey.{d}', 'CNAME')
        if recs:
            found[sel] = recs[0][:60] + ('…' if len(recs[0]) > 60 else '')
    for sub in SEND_SUBDOMAINS:
        s_spf = [t for t in txt(f'{sub}.{d}') if t.lower().startswith('v=spf1')]
        s_mx = dig(f'{sub}.{d}', 'MX')
        if s_spf or s_mx:
            found[f'{sub}.{d} (return-path)'] = f'SPF {s_spf[0] if s_spf else "-"} / MX {", ".join(s_mx) or "-"}'
    rep['dkim_and_return_path'] = found
    for k, v in found.items():
        print(f'DKIM    {k}: {v}' if 'return-path' not in k else f'RETURN  {k}: {v}')
    if not found:
        notes.append('WARN no DKIM found on common selectors. If the site sends mail through an SMTP service, '
                     'add its DKIM record or form emails will fail DMARC.')

    caa = dig(d, 'CAA')
    rep['caa'] = caa
    if caa:
        print(f'CAA     {", ".join(caa)}')
        if not any('letsencrypt' in c or 'pki.goog' in c or 'digicert' in c or 'comodoca' in c or 'sectigo' in c for c in caa):
            notes.append('WARN CAA records may block the certificate authority your host uses')

    print()
    for n in notes or ['OK nothing to flag']:
        print(n)
    rep['notes'] = notes
    if a.json:
        json.dump(rep, open(a.json, 'w'), indent=1)


if __name__ == '__main__':
    main()
