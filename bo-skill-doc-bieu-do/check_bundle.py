#!/usr/bin/env python3
"""check_bundle.py - kiểm tra tính hợp lệ của bộ skill chart-* (chạy: python check_bundle.py).

Kiểm tra: mỗi thư mục chart-* có SKILL.md với frontmatter hợp lệ; name khớp tên thư mục; description không rỗng,
tối đa 1024 ký tự, không chứa dấu ngoặc nhọn góc; SKILL.md không quá 500 dòng; các tệp được nhắc trong thân
(references/, scripts/, evals/) tồn tại; các skill chart-* được nhắc tên đều có thật; số trang [DOC tr.N] nằm trong 1..76.
Kiểm tra thêm (v1.1): mỗi tình huống trong evals/ có prompt.md (có phần đầu YAML và nội dung), case.yaml (name khớp tên
thư mục, có expected_outcome), ít nhất một tệp trong graders/ (có type, focus, weight và nội dung); tệp `files/...` được
prompt nhắc tới có tồn tại; mọi tệp .py biên dịch được; rules-spec.yaml và case.yaml đọc được nếu máy có PyYAML (không có
thì bỏ qua bước này, không tính là lỗi).
Từ v1.12.2: số phiên bản ghi trong chart-playbook/SKILL.md, rules-spec.yaml, các script và hai README phải trùng nhau.
Không cần thư viện ngoài (tự đọc frontmatter đơn giản)."""
from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_PAGE = 76


def read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def parse_frontmatter(text: str):
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---\n", 4)
    if end == -1:
        return None, text
    block, body = text[4:end], text[end + 5:]
    fm, key = {}, None
    for line in block.split("\n"):
        if re.match(r"^[A-Za-z_][A-Za-z0-9_-]*:", line):
            key, _, val = line.partition(":")
            val = val.strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
                val = val[1:-1]
            fm[key] = val
        elif key is not None and line.startswith("  "):
            fm[key] = (fm[key] + " " + line.strip()).strip()
    return fm, body


def check_evals(skills, problems, notes) -> None:
    n_cases = 0
    for name in skills:
        edir = os.path.join(ROOT, name, "evals")
        if not os.path.isdir(edir):
            continue
        for case in sorted(os.listdir(edir)):
            cdir = os.path.join(edir, case)
            if not os.path.isdir(cdir):
                continue
            n_cases += 1
            tag = f"{name}/evals/{case}"
            pm = os.path.join(cdir, "prompt.md")
            if not os.path.isfile(pm):
                problems.append(f"{tag}: thiếu prompt.md")
            else:
                fm, body = parse_frontmatter(read(pm))
                if fm is None or not body.strip():
                    problems.append(f"{tag}: prompt.md thiếu phần đầu YAML hoặc nội dung")
                for ref in set(re.findall(r"\bfiles/[A-Za-z0-9_.-]+", body)):
                    if not os.path.isfile(os.path.join(cdir, ref)):
                        problems.append(f"{tag}: prompt nhắc tệp không có: {ref}")
            cy = os.path.join(cdir, "case.yaml")
            if not os.path.isfile(cy):
                problems.append(f"{tag}: thiếu case.yaml")
            else:
                text = read(cy)
                m = re.search(r"^name:\s*(.+)$", text, re.M)
                if not m or m.group(1).strip().strip("\"'") != case:
                    problems.append(f"{tag}: name trong case.yaml không khớp tên thư mục")
                if not re.search(r"^expected_outcome:", text, re.M):
                    problems.append(f"{tag}: thiếu expected_outcome")
            gdir = os.path.join(cdir, "graders")
            graders = [g for g in os.listdir(gdir) if g.endswith(".md")] if os.path.isdir(gdir) else []
            if not graders:
                problems.append(f"{tag}: không có tiêu chí chấm trong graders/")
            for g in graders:
                gfm, gbody = parse_frontmatter(read(os.path.join(gdir, g)))
                if not gfm or not all(k in gfm for k in ("type", "focus", "weight")) or not gbody.strip():
                    problems.append(f"{tag}/graders/{g}: thiếu type, focus, weight hoặc nội dung")
    notes.append(f"evals: {n_cases} tình huống")


def check_python_and_yaml(problems, notes) -> None:
    n_py = 0
    yaml_files = []
    for dirpath, _dirs, files in os.walk(ROOT):
        for f in files:
            p = os.path.join(dirpath, f)
            if f.endswith(".py"):
                n_py += 1
                try:
                    compile(read(p), p, "exec")  # chỉ kiểm tra cú pháp, không ghi tệp .pyc
                except SyntaxError as exc:
                    problems.append(f"{os.path.relpath(p, ROOT)}: lỗi cú pháp Python dòng {exc.lineno}: {exc.msg}")
            elif f.endswith((".yaml", ".yml")):
                yaml_files.append(p)
    notes.append(f"python: {n_py} tệp đúng cú pháp")
    try:
        import yaml  # type: ignore
    except ImportError:
        notes.append("yaml: bỏ qua (máy không có PyYAML)")
        return
    for p in yaml_files:
        try:
            with open(p, encoding="utf-8") as fh:
                yaml.safe_load(fh)
        except yaml.YAMLError as exc:
            problems.append(f"{os.path.relpath(p, ROOT)}: YAML không đọc được: {str(exc).splitlines()[0]}")
    notes.append(f"yaml: {len(yaml_files)} tệp đọc được")


def check_versions(problems) -> None:
    """Số phiên bản ghi ở nhiều nơi phải bằng số trong chart-playbook/SKILL.md. README ngoài gói chỉ có trong kho gốc: không thấy thì bỏ qua."""
    book = os.path.join(ROOT, "chart-playbook")
    m = re.search(r'^\s*version: "([\d.]+)"', read(os.path.join(book, "SKILL.md")), re.M)
    if not m:
        problems.append("chart-playbook/SKILL.md: không thấy số phiên bản")
        return
    places = [(os.path.join(book, "references", "rules-spec.yaml"), r'^version: "([\d.]+)"'),
              (os.path.join(ROOT, "README.md"), r"^- (\d+\.\d+(?:\.\d+)?) \(\d"),
              (os.path.join(os.path.dirname(ROOT), "README.md"), r"Phiên bản bộ skill:\*\* `v([\d.]+)`")]
    scripts = os.path.join(book, "scripts")
    places += [(os.path.join(scripts, n), r'^VERSION = "([\d.]+)"') for n in sorted(os.listdir(scripts)) if n.endswith(".py")]
    for path, pattern in places:
        found = re.findall(pattern, read(path), re.M) if os.path.isfile(path) else []
        if found and found[-1] != m.group(1):                    # lịch sử phiên bản: lấy dòng cuối
            problems.append(f"{os.path.relpath(path, ROOT)}: ghi phiên bản {found[-1]}, chart-playbook ghi {m.group(1)}")


def main() -> int:
    problems, notes = [], []
    skills = sorted(d for d in os.listdir(ROOT) if d.startswith("chart-") and os.path.isdir(os.path.join(ROOT, d)))
    if not skills:
        print("Không thấy thư mục chart-*")
        return 1
    for name in skills:
        sdir = os.path.join(ROOT, name)
        p = os.path.join(sdir, "SKILL.md")
        if not os.path.isfile(p):
            problems.append(f"{name}: thiếu SKILL.md")
            continue
        text = read(p)
        fm, body = parse_frontmatter(text)
        if fm is None:
            problems.append(f"{name}: frontmatter không hợp lệ")
            continue
        if fm.get("name") != name:
            problems.append(f"{name}: name '{fm.get('name')}' khác tên thư mục")
        if not NAME_RE.match(fm.get("name", "")) or len(fm.get("name", "")) > 64:
            problems.append(f"{name}: name không đúng định dạng kebab-case <= 64")
        desc = fm.get("description", "")
        if not desc:
            problems.append(f"{name}: description rỗng")
        if len(desc) > 1024:
            problems.append(f"{name}: description dài {len(desc)} > 1024")
        if "<" in desc or ">" in desc:
            problems.append(f"{name}: description chứa dấu ngoặc nhọn góc")
        lines = text.count("\n") + 1
        if lines > 500:
            problems.append(f"{name}: SKILL.md dài {lines} dòng > 500")
        notes.append(f"{name}: {lines} dòng, description {len(desc)} ký tự")
        # tệp được nhắc
        # đường dẫn trần (references/..., scripts/..., evals/...) phải nằm trong chính skill này;
        # đường dẫn có tiền tố chart-xxx/ được tính từ gốc bộ skill (an toàn khi chép riêng một skill)
        for ref in set(re.findall(r"`((?:chart-[a-z0-9-]+/)?(?:references|scripts|evals)/[A-Za-z0-9_./-]+)`", body)):
            base = ROOT if ref.startswith("chart-") else sdir
            if not os.path.exists(os.path.join(base, ref.rstrip("/"))):
                problems.append(f"{name}: tệp được nhắc không tồn tại: {ref}")
        # skill được nhắc
        for ref in set(re.findall(r"`(chart-[a-z0-9-]+)`", body)):
            if ref not in skills:
                problems.append(f"{name}: nhắc tới skill không tồn tại: {ref}")
        # số trang
        for chunk in re.findall(r"\[DOC tr\.([0-9,\s–-]+)\]", body):
            for num in re.findall(r"\d+", chunk):
                if not 1 <= int(num) <= MAX_PAGE:
                    problems.append(f"{name}: số trang ngoài phạm vi: {num}")
    check_evals(skills, problems, notes)
    check_python_and_yaml(problems, notes)
    check_versions(problems)
    print("\n".join(notes))
    if problems:
        print("\nVẤN ĐỀ:")
        print("\n".join("- " + x for x in problems))
        return 1
    print(f"\nĐạt: {len(skills)} skill hợp lệ.")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
