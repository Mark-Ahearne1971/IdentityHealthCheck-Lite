#!/usr/bin/env python3
"""Generate a simple Markdown and HTML report from inventory + score.
Supports either legacy inventory shape (Users/Groups/...) or normalized Identities.
Writes {out}.md and {out}.html. Optionally attempts PDF via wkhtmltopdf.
"""
import os
import json
import argparse
from datetime import datetime
import markdown
import shutil
import subprocess
from jinja2 import Environment, FileSystemLoader, select_autoescape

def load_json(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)

def inventory_summary(inv):
    if 'Identities' in inv:
        user_count = len(inv.get('Identities', []))
        group_count = 0
        role_count = 0
        trust_count = 0
    else:
        user_count = len(inv.get('Users', []))
        group_count = len(inv.get('Groups', []))
        role_count = len(inv.get('Roles', []))
        trust_count = len(inv.get('Trusts', []))
    return user_count, group_count, role_count, trust_count

def render_template_from_path(env, template_path, ctx):
    if os.path.isabs(template_path) and os.path.exists(template_path):
        with open(template_path, 'r', encoding='utf-8') as f:
            tpl = env.from_string(f.read())
            return tpl.render(**ctx)
    if os.path.exists(template_path):
        with open(template_path, 'r', encoding='utf-8') as f:
            tpl = env.from_string(f.read())
            return tpl.render(**ctx)
    tmpl = env.get_template(template_path)
    return tmpl.render(**ctx)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inventory', required=True)
    parser.add_argument('--score', required=True)
    parser.add_argument('--out', default='report')
    parser.add_argument('--template', default='reporting/templates/audit_report.md.j2')
    parser.add_argument('--pdf', action='store_true', help='Attempt to generate PDF using wkhtmltopdf if available')
    args = parser.parse_args()

    inv = load_json(args.inventory)
    score = load_json(args.score)
    user_count, group_count, role_count, trust_count = inventory_summary(inv)

    ctx = {
        'generated': datetime.utcnow().isoformat() + 'Z',
        'score': score.get('score'),
        'hits': score.get('hits', []),
        'blast_radius': score.get('blast_radius'),
        'worst_identity': score.get('worst_identity'),
        'worst_hop': score.get('worst_hop_to_tier0'),
        'counts': {'Identities': len(inv.get('Identities', []))},
        'source_counts': inv.get('SourceCounts', {}),
        'normalized_path': args.inventory,
        'score_path': args.score,
        'canonical_version': '1'
    }

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    reporting_dir = os.path.dirname(__file__)
    template_dir = os.path.join(reporting_dir, 'templates')
    loader_paths = [os.path.abspath('.'), repo_root, reporting_dir, template_dir]
    env = Environment(loader=FileSystemLoader(loader_paths), autoescape=select_autoescape())

    md = render_template_from_path(env, args.template, ctx)

    md_path = args.out + '.md'
    html_path = args.out + '.html'
    pdf_path = args.out + '.pdf'
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write(md)

    html = markdown.markdown(md, extensions=['fenced_code', 'tables'])
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html)

    if args.pdf:
        wk = shutil.which('wkhtmltopdf')
        if wk:
            try:
                subprocess.check_call([wk, html_path, pdf_path])
                print(f'Wrote {md_path}, {html_path}, and {pdf_path}')
            except subprocess.CalledProcessError:
                print('wkhtmltopdf failed; PDF not generated')
        else:
            print('wkhtmltopdf not found; PDF not generated')
    else:
        print(f'Wrote {md_path} and {html_path}')

if __name__ == '__main__':
    main()
