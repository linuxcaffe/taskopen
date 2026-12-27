"""taskopen against made-up tasks in a throwaway HOME: real `task` (and hledger), stand-ins for the rest."""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / 'taskopen'
RULES = REPO / 'taskopen.rc'


class Box:
    def __init__(self, home):
        self.home = home
        self.rc = home / 'rules.rc'
        (home / 'bin').mkdir()
        for name in ('xdg-open', 'open', 'nb', 'ed-stub'):
            self.stub(name, f'printf "{name}"; printf " <%s>" "$@"; echo')
        (home / 'taskrc').write_text(f'data.location={home}/data\nhooks=off\nconfirmation=no\n'
                                     'context.home.read=+home\ncontext.home.write=\n')
        self.env = {'HOME': str(home), 'TASKRC': str(home / 'taskrc'), 'LANG': 'C.UTF-8', 'SECRET_TOKEN': 'hunter2',
                    'PATH': f"{home}/bin:{REPO}/scripts:{os.environ['PATH']}",
                    'LEDGER_FILE': str(home / 'test.journal')}

    def stub(self, name, body):
        p = self.home / 'bin' / name
        p.write_text(f'#!/bin/sh\n{body}\n')
        p.chmod(0o755)

    def task(self, *args):
        return subprocess.run(['task', *args], env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL)

    def add(self, *annotations, tags=()):
        self.task('add', *tags, '--', 'made-up')
        uuid = self.task('rc.verbose=nothing', '+LATEST', 'uuids').stdout.strip()
        for a in annotations:
            assert self.task(uuid, 'annotate', '--', a).returncode == 0
        return uuid

    def open(self, *args, rules=None, stdin=''):
        if rules is not None:
            self.rc.write_text(rules)
        cfg = [f'-c={self.rc if rules is not None else RULES}']
        return subprocess.run([BIN, *cfg, *args], env=self.env, capture_output=True, text=True, input=stdin)


@pytest.fixture
def box(tmp_path):
    return Box(tmp_path)


# ── the engine ──

def test_plain_text_annotation(box):
    u = box.add('call the plumber')
    r = box.open(u, rules='[Actions]\ncall.regex="call (.*)"\ncall.command="echo CALL $LAST_MATCH"\n')
    assert r.stdout == 'CALL the plumber\n'


def test_annotation_of_several_lines(box):
    u = box.add('plan: first line\nsee https://example.com/x\tend')
    r = box.open(u, rules='[Actions]\nt.labelregex="plan"\nt.command="echo \\"$FILE\\""\n')
    assert r.stdout == 'first line\nsee https://example.com/x\tend\n'
    assert box.open(u).stdout == 'xdg-open <https://example.com/x>\n'


def test_label_is_matched_whole(box):
    rules = '[Actions]\nt.labelregex="evil"\nt.command="echo $FILE"\n'
    assert box.open(box.add('evil: yes'), rules=rules).stdout == 'yes\n'
    assert 'No actions' in box.open(box.add('evilish: no'), rules=rules).stdout


def test_regex_matches_from_the_start_not_the_whole(box):
    rules = '[Actions]\nt.regex="call"\nt.command="echo HIT"\n'
    assert box.open(box.add('call me'), rules=rules).stdout == 'HIT\n'
    assert 'No actions' in box.open(box.add('please call'), rules=rules).stdout


def test_own_rules_beat_built_in_ones(box):
    u = box.add('thing: /tmp/thing.txt')
    r = box.open(u, rules='[Actions]\nthing.labelregex="thing"\nthing.command="echo MINE"\n')
    assert r.stdout == 'MINE\n'


def test_file_order_wins_over_built_in_order(box):
    u = box.add('/tmp/thing.txt')
    r = box.open(u, rules='[Actions]\nz.command="echo Z"\nfiles.command="echo FILES"\n')
    assert r.stdout == 'Z\n'


def test_built_in_rules_survive_a_partial_override(box):
    u = box.add('/tmp/a b.txt')
    assert box.open(u, rules='[Actions]\nfiles.command="echo F"\n').stdout == 'F\n'
    assert box.open(u, rules='').stdout.endswith('open </tmp/a b.txt>\n')


def test_failure_never_prints_the_environment(box):
    r = box.open(box.add('thing: x'), rules='[Actions]\nt.command="exit 7"\n')
    out = r.stdout + r.stderr
    assert r.returncode == 7 and 'exit 7' in out and 'thing: x' in out
    assert 'hunter2' not in out and 'SECRET_TOKEN' not in out


def test_no_config_and_no_terminal(box):
    u = box.add('https://example.com')
    r = subprocess.run([BIN, u], env=box.env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 0 and 'example.com' in r.stdout and 'create it' not in r.stdout
    assert not (box.home / '.taskopenrc').exists()


def test_fleet_config_is_found(box):
    d = box.home / '.task' / 'config'
    d.mkdir(parents=True)
    (d / 'taskopen.rc').write_text('[Actions]\nt.command="echo FLEET"\n')
    u = box.add('anything')
    r = subprocess.run([BIN, u], env=box.env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert r.stdout == 'FLEET\n'


def test_annotation_text_is_not_run(box):
    u = box.add('evil: $(touch PWNED); touch PWNED')
    r = box.open(u, rules='[Actions]\nt.command="echo \\"$FILE\\""\n')
    assert r.stdout == '$(touch PWNED); touch PWNED\n'


def test_menu_end_of_input_chooses_nothing(box):
    u = box.add('one', 'two')
    r = box.open(u, rules='[Actions]\nt.command="echo RAN"\n')
    assert r.returncode == 0 and 'RAN' not in r.stdout and 'Traceback' not in r.stderr


def test_menu_choice(box):
    u = box.add('one', 'two')
    r = box.open(u, rules='[Actions]\nt.command="echo RAN $FILE"\n', stdin='2\n')
    assert 'RAN two' in r.stdout and 'RAN one' not in r.stdout


def test_a_named_task_ignores_status_and_context(box):
    rules = '[Actions]\nt.command="echo HIT"\n'
    done, other = box.add('x'), box.add('y')
    box.task(done, 'done')
    box.task('context', 'home')
    assert box.open(done, rules=rules).stdout == 'HIT\n'
    assert box.open(done[:8], rules=rules).stdout == 'HIT\n'
    assert box.open(other, rules=rules).stdout == 'HIT\n'
    assert 'No actions' in box.open('made-up', rules=rules).stdout
    assert box.open('-A', 'batch', rules=rules).stdout == 'HIT\nHIT\n'


def test_no_label_warning_for_other_attributes(box):
    r = box.open(box.add(), rules='[Actions]\nd.target="description"\nd.command="echo $FILE"\n')
    assert r.stdout == 'made-up\n'


def test_modes_are_honoured(box):
    u = box.add('x')
    rules = '[Actions]\na.command="echo ANY"\na.modes="any"\nb.command="echo BATCH"\nb.modes="batch"\n'
    assert box.open('any', u, rules=rules).stdout == 'ANY\n'
    assert box.open('batch', u, rules=rules).stdout == 'BATCH\n'
    assert 'No actions' in box.open(u, rules=rules).stdout


# ── the label rules, taskopen.rc ──

@pytest.mark.parametrize('annotation, expected', [
    ('nb: tw:docs/a plan.md', 'nb <show> <tw:docs/a plan.md>'),
    ('nb: tasks:42', 'nb <show> <tasks:42>'),
    ('nb: tw:docs/', 'nb <ls> <tw:docs/>'),
    ('nb: order-the-tiles.md', 'nb <show> <tasknotes:order-the-tiles.md>'),
    ('NB: tasks:42', 'nb <show> <tasks:42>'),
    ('File: /nowhere/a.txt', 'xdg-open </nowhere/a.txt>'),
    ('nb:', None),
    ('nb: tw:', None),
    ('url: https://example.com/a?b=1&c=2', 'xdg-open <https://example.com/a?b=1&c=2>'),
    ('https://example.com', 'xdg-open <https://example.com>'),
    ('see https://example.com/x for more', 'xdg-open <https://example.com/x>'),
    ('look at www.example.com', 'xdg-open <https://www.example.com>'),
    ('file: /nowhere/a b.txt', 'xdg-open </nowhere/a b.txt>'),
    ('/nowhere/a.txt', None),
    ('/api/launch is broken', None),
    ('Notes', None),
    ('just some words', None),
])
def test_label_rules(box, annotation, expected):
    out = box.open(box.add(annotation)).stdout
    assert out == (f'{expected}\n' if expected else 'No actions applicable.\n')


def test_path_that_exists_under_any_label(box):
    f = box.home / 'a b.txt'
    f.write_text('')
    for a in ('~/a b.txt', str(f), 'plan: ~/a b.txt'):
        assert box.open(box.add(a)).stdout == f'xdg-open <{f}>\n'


def test_any_offers_the_alternatives(box):
    out = box.open('any', box.add('nb: tw:plan.md'), stdin='2\n').stdout
    assert 'nb <edit> <tw:plan.md>' in out
    assert 'nb-web' in out


def test_nb_web_address_is_encoded(box):
    u = box.add('nb: tw:a plan #2, 50% $(touch PWNED) é.md')
    out = box.open('batch', '--include=nb-web', u, rules=RULES.read_text().replace('nb-web.modes         = "any"', '')).stdout
    assert out == 'xdg-open <http://localhost:5001/#tw%3Aa%20plan%20%232%2C%2050%25%20%24%28touch%20PWNED%29%20%C3%A9.md>\n'


@pytest.mark.skipif(not shutil.which('hledger'), reason='needs hledger')
def test_ledger(box):
    (box.home / 'test.journal').write_text(
        '2026-12-01 Rent (Rd 9)\n  expenses:rent  $10\n  assets:bank\n\n'
        '2026-12-20 Rent (Rd 9)\n  expenses:rent  $20\n  assets:bank\n')
    exact = box.open(box.add('ledger: Rent (Rd 9) 2026-12-01'))
    assert '$10' in exact.stdout and 'nearest' not in exact.stdout and '$20' not in exact.stdout
    near = box.open(box.add('ledger: Rent (Rd 9) 2026-12-04')).stdout
    assert 'none on 2026-12-04' in near and '$10' in near and '$20' not in near
    gone = box.open(box.add('ledger: Nobody 2026-12-04'))
    assert gone.returncode and 'no transaction for "Nobody"' in gone.stderr
    queued = box.open(box.add('ledger: Rent (Rd 9) 2026-12-01 (queued — run hledger add)'))
    assert '$10' in queued.stdout


# ── the package ──

def test_editor_from_the_environment(box):
    u = box.add('~/plan.txt')
    (box.home / 'plan.txt').write_text('x')
    box.env['EDITOR'] = 'ed-stub'
    r = box.open('any', '--include=file-edit', u)
    assert r.stdout == f'ed-stub <{box.home}/plan.txt>\n'


def test_one_version_everywhere():
    def grab(name, pattern):
        return re.search(pattern, (REPO / name).read_text(), re.M).group(1)
    assert len({grab('taskopen.nimble', r'^version\s*= "(.*)"'), grab('taskopen.meta', r'^version=(.*)'),
                grab('taskopen.install', r'^VERSION="(.*)"'), grab('taskopen-build', r'^VERSION=(.*)'),
                grab('NEWS', r'^New in taskopen (\S+)')}) == 1


def test_man_page_lists_every_rule():
    page = (REPO / 'doc/man/taskopenrc.5.md').read_text()
    for rule in re.findall(r'^([\w-]+)\.command', RULES.read_text(), re.M):
        assert f'| `{rule}` ' in page
