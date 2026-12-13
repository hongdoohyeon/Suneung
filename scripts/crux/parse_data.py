"""Parse Crux data.js as data only (no JS execution).
Strips // comments (outside strings) and trailing commas, then json-loads. Keeps every value as the original string."""
import json, re, sys

def strip_comments(text):
    out, comments = [], []
    for ln, line in enumerate(text.split('\n'), 1):
        i, in_str = 0, False
        while i < len(line):
            ch = line[i]
            if ch == '"' and (i == 0 or line[i-1] != '\\'):
                in_str = not in_str
            elif not in_str and line.startswith('//', i):
                comments.append((ln, line[i+2:].strip()))
                line = line[:i]
                break
            i += 1
        out.append(line)
    return '\n'.join(out), comments

def load(path):
    t = open(path, encoding='utf-8').read()
    m = re.match(r'\s*let data\s*=\s*', t)
    assert m, 'unexpected header'
    body, comments = strip_comments(t[m.end():])
    body = body.rstrip().rstrip(';')
    body = re.sub(r',(\s*[\]}])', r'\1', body)
    body = re.sub(r"'([^'\"\n]*)'(\s*:)", r'"\1"\2', body)
    return json.loads(body, parse_float=str, parse_int=str), comments

if __name__ == '__main__':
    d, c = load(sys.argv[1])
    print(len(d), c)
